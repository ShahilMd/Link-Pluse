import { Pool } from "pg";
import { betterAuth } from "better-auth";
import { jwt } from "better-auth/plugins";

import { sendAuthEmail } from "./email";

// The migration CLI and the scripts read the same file the development
// server does, so the settings never drift between them.
if (!process.env.BETTER_AUTH_SECRET) {
  try {
    process.loadEnvFile(".env.local");
  } catch {
    // No local file. The environment provides the settings.
  }
}

/**
 * The identity provider.
 *
 * Better Auth owns credentials, sessions and the signing keys. The FastAPI
 * service is a resource API: it verifies the JWT this server issues and
 * never sees a password.
 *
 * The tables are prefixed so the auth server and the resource API can live
 * in separate databases on the same PostgreSQL instance.
 */

const baseURL = process.env.BETTER_AUTH_URL ?? "http://localhost:3000";

/** The page that confirms the address and then opens the dashboard. */
function verificationPageUrl(token: string): string {
  return `${baseURL}/verify-email?token=${encodeURIComponent(token)}&callbackURL=${encodeURIComponent("/dashboard")}`;
}

/** The page that lets the creator choose a new password. */
function resetPageUrl(token: string): string {
  return `${baseURL}/reset-password?token=${encodeURIComponent(token)}`;
}

export const auth = betterAuth({
  appName: "LinkPulse",

  database: new Pool({
    connectionString:
      process.env.AUTH_DATABASE_URL ??
      "postgresql://linkpulse_auth:linkpulse_auth_pass@127.0.0.1:5433/linkpulse_auth",
  }),

  secret: process.env.BETTER_AUTH_SECRET,

  baseURL,

  emailAndPassword: {
    enabled: true,
    // A creator must prove the address before a public link exists.
    requireEmailVerification: true,
    autoSignIn: false,
    revokeSessionsOnPasswordReset: true,
    sendResetPassword: async ({ user, token }) => {
      void sendAuthEmail({
        to: user.email,
        subject: "Reset your LinkPulse password",
        text: `Use this link to choose a new password:\n\n${resetPageUrl(token)}\n\nIf you did not ask for this, you can ignore this message.`,
      });
    },
  },

  emailVerification: {
    autoSignInAfterVerification: true,
    sendVerificationEmail: async ({ user, token }) => {
      void sendAuthEmail({
        to: user.email,
        subject: "Verify your LinkPulse email address",
        text: `Confirm your address to start using LinkPulse:\n\n${verificationPageUrl(token)}\n\nIf you did not create this account, you can ignore this message.`,
      });
    },
  },

  session: {
    modelName: "auth_session",
    expiresIn: 60 * 60 * 24 * 7,
    updateAge: 60 * 60 * 24,
    cookieCache: {
      enabled: true,
      maxAge: 5 * 60,
    },
  },

  user: {
    modelName: "auth_user",
  },

  account: {
    modelName: "auth_account",
  },

  verification: {
    modelName: "auth_verification",
  },

  advanced: {
    database: {
      generateId: "uuid",
    },
    useSecureCookies: process.env.NODE_ENV === "production",
    cookiePrefix: "linkpulse",
  },

  rateLimit: {
    enabled: true,
    window: 60,
    max: 20,
  },

  plugins: [
    jwt({
      jwks: {
        keyPairConfig: {
          alg: "RS256",
        },
      },
      jwt: {
        issuer: baseURL,
        audience: baseURL,
        expirationTime: "15m",
      },
    }),
  ],
});
