#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

import os
from flask import request, Flask, jsonify
from gevent import pywsgi
import cv2
import numpy as np
import subprocess
app = Flask(__name__)

def adb_shell(cmd):
    res = subprocess.Popen(cmd, shell=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    result = res.stdout.read()
    res.wait()
    res.stdout.close()
    return result
@app.route('/osra', methods=['POST', 'GET'])
def get_mac_add():
    f_obj_tt = request.files
    f_obj = f_obj_tt.get('file')
    b_str_image = f_obj.read()
    img_decode = cv2.imdecode(np.frombuffer(b_str_image, np.uint8), cv2.IMREAD_COLOR)
    cv2.imwrite('/mnt/e/gg.png', img_decode)
    # a = os.popen("osra /mne/e/gg.png")
    # ts = a.read()
    tt = adb_shell("osra /mnt/e/gg.png")
    tt = tt.strip()
    # tt = os.system("osra /mne/e/gg.png")
    return jsonify({'data':tt.decode('utf-8'), 'message':'ok', 'code': 200})

if __name__ == '__main__':
    # app.run(host='0.0.0.0', port=7172, threaded=True)
    server = pywsgi.WSGIServer(('0.0.0.0', 3333), app)
    server.serve_forever()