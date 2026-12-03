"""用户认证路由：注册、登录、注销、获取当前用户。"""
from fastapi import APIRouter, Depends, Header, HTTPException

from app.models.schemas import RegisterRequest, LoginRequest, UserOut
from app.services import auth_service

router = APIRouter()


def _get_token(authorization: str = Header(None)) -> str:
    """从 Authorization 头提取 token。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或缺少认证信息")
    return authorization[len("Bearer "):].strip()


def require_user(authorization: str = Header(None)) -> dict:
    """依赖注入：校验 token，返回当前用户。"""
    token = _get_token(authorization)
    user = auth_service.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return user


@router.post("/register", response_model=UserOut)
def register(req: RegisterRequest):
    try:
        user = auth_service.register(req.username, req.password, req.nickname)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return UserOut(**user)


@router.post("/login", response_model=UserOut)
def login(req: LoginRequest):
    try:
        user = auth_service.login(req.username, req.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    return UserOut(**user)


@router.post("/logout")
def logout(authorization: str = Header(None)):
    token = _get_token(authorization)
    auth_service.logout(token)
    return {"message": "已退出登录"}


@router.get("/me", response_model=UserOut)
def me(user: dict = Depends(require_user)):
    return UserOut(**user)
