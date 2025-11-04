# coding: utf-8
import tornado.ioloop, datetime
from tornado.web import Application, RequestHandler
from concurrent.futures import ThreadPoolExecutor
from tornado.gen import coroutine
from tornado.concurrent import run_on_executor
from fei.intelligent_matching import pack,pack_batch
import json

class IndexHandler(RequestHandler):
    def get(self):
        self.write('bill_AI测试')

# 单次配票
class bill_AI(RequestHandler):
    executor = ThreadPoolExecutor(1)
    @coroutine
    def post(self):
        ip = self.request.host
        path = self.request.uri
        data = json.loads(self.request.body)
        used_time = datetime.datetime.now()
        remote_ip = self.request.remote_ip
        l = yield self.dectation(ip, path, used_time, remote_ip, data)
        self.write(str(l).replace("'", '"'))
    @run_on_executor
    def dectation(self, ip, path, used_time, remote_ip, data):
        try:
            p,log = pack(
                w=list(data['bills']), 
                c=data['payamount'],
                payment_order_id=data.get('payment_order_id',''),
                sortmode=int(data.get('sortmode',0)), 
                residual=data.get('residual',10000))
            response = str(p)
        except Exception as e:
            print(e)
            response = str({'success':0})

        return response
    
# 批量配票
class bill_AI_batch(RequestHandler):
    executor = ThreadPoolExecutor(1)
    @coroutine
    def post(self):
        ip = self.request.host
        path = self.request.uri
        data = json.loads(self.request.body)
        used_time = datetime.datetime.now()
        remote_ip = self.request.remote_ip
        l = yield self.dectation(ip, path, used_time, remote_ip, data)
        self.write(str(l).replace("'", '"'))
    @run_on_executor
    def dectation(self, ip, path, used_time, remote_ip, data):
        try:
            p,log = pack_batch(
                bills=list(data['bills']), 
                payment_order_list=data['payment_order_list'], 
                reverse=data.get('reverse',True),
                sortmode=int(data.get('sortmode',0)), 
                residual=data.get('residual',10000))
            response = str(p)
        except Exception as e:
            print(e)
            response = str({'success':0,'completed_num':0})

        return response


app = Application([
    (r"/", IndexHandler),
    (r'/bill_AI', bill_AI),
    (r'/bill_AI_batch', bill_AI_batch),
])

if __name__ == '__main__':
    app.listen(8887)
    print('started')
    tornado.ioloop.IOLoop.instance().start()