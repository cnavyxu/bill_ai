#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

from pydantic import BaseModel, Field
from typing import List, Any
class SingleBill(BaseModel):
    payamount:Any
    residual:Any=10000.0
    sortmode:int = 0
    payment_order_id:str=''
    bills:List




class BatchBill(BaseModel):
    bills: List
    reverse:int = 1
    payment_order_list: List
    sortmode: int = 0
    residual: Any = 10000.0