from datetime import datetime
from pydantic import BaseModel, ConfigDict, HttpUrl


class ShortLinkCreate(BaseModel):
    original_url: HttpUrl
    


class ShortLinkResponse(BaseModel):
    id:int
    original_url: str
    short_code: str
    short_url: str
    
    model_config = ConfigDict(from_attributes=True)
    

class LinkAnalyticResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime