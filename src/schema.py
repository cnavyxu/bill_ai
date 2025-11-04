#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from typing import List, Any
class SingleBill(BaseModel):
    payamount: Any
    residual: Any = 10000.0
    sortmode: int = 0
    payment_order_id: Any
    bills: List
    threshold: float = 1.0





class SingleBillV2(BaseModel):
    payamount: Any
    residual: Any = 10000.0
    sortmode: int = 0
    payment_order_id: Any
    bills: List
    orgName: str = ""
    minSplitAmount: Any = 1
    selectConditions: Any = {}


class SingleBillV3(BaseModel):
    customerCode: str = ''
    tenantId: str = ''
    timestamp: str = ''
    digest: str = ''
    batchNo: str = ''
    version: str = ''
    bills: List
    payamount: Any
    sortmode: int = 0
    residual: Any = 10000.0
    payment_order_id: str = ''
    orgName: str = ''
    orgId: str = ''
    minSplitAmount: Any = 1
    selectConditions: Any = {}
    isPreresolution: str = '0'
    sortRules: List = []
    backPath: List = []
    counterpartyId: str = ''
    billCanSelectedNum: int = 100
    splitRlue: str = '2'
    minNeedSpiltAmount: Any = 1
    splitBillFavorite: str = '2'


class BatchBillV3(BaseModel):
    customerCode: str = ''
    tenantId: str = ''
    timestamp: str = ''
    digest: str = ''
    batchNo: str = ''
    version: str = ''
    payment_order_list: List = []
    reverse: int = 1
    sortmode: int = 0
    residual: float = 10000
    minSplitAmount: Any = 0
    isPreresolution: str = '0'
    sortRules: List = []
    backPath: List = []
    billCanSelectedNum: int = 100000
    minNeedSpiltAmount: float = 0
    splitBillFavorite: str = '2'
    isEqualsPayAmount: str = '1'
    isHighWeightFillBill: str = '0'




class SingleBillDiscount(BaseModel):
    payamount: float
    residual: float = Field(default=10000)
    sortmode: int = Field(default=0)
    payment_order_id: str = Field(default='')
    bills: List
    bill_num: int



class BatchBill(BaseModel):
    version: str = ''
    bills: List
    reverse: int = 1
    payment_order_list: List
    sortmode: int = 0
    residual: Any = 10000.0




class BatchBillNewV2(BaseModel):
    batchNo: str = ''
    reverse: int = 1
    payment_order_list: List = []
    sortmode: int = 0
    residual: Any = 10000.0
    minSplitAmount: int = 1



class BatchBillNew(BaseModel):
    reverse: int = 1
    payment_order_list: List = []
    sortmode: int = 0
    residual: Any = 10000.0