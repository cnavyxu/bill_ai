#-- coding: utf-8 --
#@time : 
#@author : weidong
#@software: pycharm

import db

if __name__ == '__main__':
    a = db.bill_element('jwd0', 20)
    b = db.bill_element('jwd1', 30)
    c = db.bill_element('jwd2', 40)
    d = db.bill_element('jwd3', 50)
    e = db.bill_element('jwd4', 60)
    f = db.bill_element('jwd4', 70)
    tt = db.db_process([a, b, c,d, e, f], 269, 0, True)
    db.pps({"jwd":"hha", "kkd":"adad"})
    print('aaaa')