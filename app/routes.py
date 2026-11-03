import string
import secrets

from sqlalchemy.orm import Session
from sqlalchemy import select, func
from fastapi import HTTPException, status, APIRouter, Request, Depends
from fastapi.responses import RedirectResponse

from app.schemas import (
    ShortLinkCreate, 
    ShortLinkResponse,
    LinkAnalyticResponse
)
from app.database import get_db
from app.models import ShortLink, ClickEvents


api_router= APIRouter(
    prefix="/api/v1/links",
    tags=["Links"]
)

redirect_router = APIRouter(
    tags=["Redirects"]
)

def generate_short_code(length: int = 7) -> str:


    if not isinstance(length, int) or isinstance(length, bool):
        raise TypeError("length must be a string")

    if length <=0:
        raise ValueError("length should be grater then 0")

    characters = string.ascii_letters + string.digits
    
    return ''.join(secrets.choice(characters) for _ in range(length))


@api_router.post(
    "",
    response_model=ShortLinkResponse,
    status_code= status.HTTP_201_CREATED
)
def create_short_link(
    payload: ShortLinkCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Creates a new short link for the provided original URL."""
    
    short_code= generate_short_code()

   
    
    link = ShortLink(
        original_url = str(payload.original_url),
        short_code = short_code
    )
    
    db.add(link)
    db.commit()
    db.refresh(link)
    
    short_url = (
        f"{str(request.base_url).rstrip('/')}"
        f"/{link.short_code}"
    )
    
    return ShortLinkResponse(
        id=link.id,
        original_url=link.original_url,
        short_code=link.short_code,
        short_url=short_url
    )
    
    
    
    
@api_router.get(
    "/{link_id}/analytics",
    response_model= LinkAnalyticResponse
) 
def get_link_analytic(
    link_id:int,
    request: Request,
    db: Session = Depends(get_db)
):
    link = db.get(ShortLink, link_id)
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url"
        )
    
    statement = (
        select(func.count())
        .select_from(ClickEvents)
        .where(ClickEvents.short_link_id == link_id)
    )
    
    
    total_clicks = db.scalar(statement) or 0
    
    
    return LinkAnalyticResponse(
        short_code=link.short_code,
        original_url=link.original_url,
        total_clicks=total_clicks,
        created_at=link.created_at,
    )
    
    
    
    
    
@redirect_router.get("/{short_code}")
def redirect_to_original_url(
    short_code: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Redirects to the original URL based on the provided short code."""
    statment =  select(
        ShortLink
        ).where(
            ShortLink.short_code == short_code
        )

    result = db.scalar(statment)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short link not found"
        )
    
    click_event = ClickEvents(
        short_link_id = result.id,
        referrer = request.headers.get("referer"),
        user_agent = request.headers.get("user-agent")
    )
        
    db.add(click_event)
    db.commit()
    
    return RedirectResponse(
        url=result.original_url,
        status_code=status.HTTP_302_FOUND
    )
    
    
    
    