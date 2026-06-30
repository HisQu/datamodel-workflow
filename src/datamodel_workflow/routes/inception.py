from fastapi import APIRouter, Depends, HTTPException, Request
import requests

from ..auth import get_authorized_user, get_authorized_root_user, get_current_user


def create_inception_router() -> APIRouter:
    
    router = APIRouter()

    @router.get("/inception/redirect")
    async def get_inception_html(
        current_user=Depends(get_current_user)
    ):
        headers = {
            "remote_user": current_user.username
        }
        response = requests.get("http://mephisto.inf-ki.uni-jena.de:8080", headers=headers)
        return response.body()

    @router.get("/inception/init")
    async def init_inception_user(
        current_user=Depends(get_current_user)
    ):
        headers = {
            "remote_user": current_user.username
        }
        response = requests.get("http://mephisto.inf-ki.uni-jena.de:8080", headers=headers)
        return response

    return router