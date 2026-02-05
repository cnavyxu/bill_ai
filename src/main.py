#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm
import sys
sys.path.append('../../bill_ai_hx')
sys.path.append('../../bill_ai')
import uvicorn
port = sys.argv[1]
# port = 3266
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
log_config = uvicorn.config.LOGGING_CONFIG
from app_dd import base_router
from app_v3 import base_router_v3
from app_v4 import base_router_v4
from app_weixingshihua import weixingshihua_router
from app_longji import longji_router
log_config["formatters"]["access"]["fmt"] = "%(asctime)s - %(levelname)s - %(message)s"
log_config["formatters"]["default"]["fmt"] = "%(asctime)s - %(levelname)s - %(message)s"
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(base_router, prefix='', tags=["老接口"])
app.include_router(longji_router, prefix='/longji', tags=["隆基绿能定制化接口"])
app.include_router(base_router_v4, prefix='/v3', tags=["20250720需求版本"])
app.include_router(base_router_v3, prefix='/v2', tags=["20240813重构版本"])
app.include_router(weixingshihua_router, prefix='/weixing', tags=["卫星石化定制化接口"])
import time
import gc


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = str(time.perf_counter()-start_time)
    gc.collect()
    return response




if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=int(port), log_config=log_config)
