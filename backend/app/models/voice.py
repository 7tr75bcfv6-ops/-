from pydantic import BaseModel, Field


class SpeechSynthesisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    rate: float = Field(default=1.0, ge=0.6, le=1.6)
    volume: int = Field(default=72, ge=0, le=100)
    voice: str = Field(default="xiaoyan", max_length=40)


class SpeechSynthesisResponse(BaseModel):
    mode: str
    subtitle: str
    audio_url: str
