import { mkdir, appendFile } from "node:fs/promises";
import path from "node:path";

/**
 * The mail transport for the auth server.
 *
 * There is no paid provider yet, so the messages are written to an outbox
 * file and logged. That keeps the verification and reset flows testable
 * end to end without an email account. Setting AUTH_EMAIL_WEBHOOK sends
 * the message to a real provider instead.
 */

export type AuthEmail = {
  to: string;
  subject: string;
  text: string;
};

const OUTBOX_DIR = path.join(process.cwd(), ".auth-outbox");

export async function sendAuthEmail(message: AuthEmail): Promise<void> {
  const webhook = process.env.AUTH_EMAIL_WEBHOOK;

  if (webhook) {
    const response = await fetch(webhook, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(message),
    });

    if (!response.ok) {
      throw new Error(`The mail webhook answered with ${response.status}`);
    }

    return;
  }

  await mkdir(OUTBOX_DIR, { recursive: true });

  const entry = [
    `--- ${new Date().toISOString()}`,
    `to: ${message.to}`,
    `subject: ${message.subject}`,
    "",
    message.text,
    "",
  ].join("\n");

  await appendFile(path.join(OUTBOX_DIR, "outbox.log"), entry, "utf8");

  console.log(`[auth] email for ${message.to}: ${message.subject}\n${message.text}`);
}
