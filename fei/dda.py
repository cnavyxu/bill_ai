import os
import glob
import json
import base64
import numpy as np
import cv2

def bs64toimg(str_image):
    b_str_image = str_image.encode('utf-8')
    b_str_image = base64.b64decode(b_str_image)
    nparr = np.fromstring(b_str_image, np.uint8)
    img_decode = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    return img_decode
if __name__ == '__main__':
    all_dict = {}
    dir1 = '/mnt/e/BaiduNetdiskDownload/屏幕数据全部'
    name_list = os.listdir(dir1)
    for name in name_list:
        if name.split('.')[-1] == 'png':
            continue
        path = os.path.join(dir1, name)
        json_data = json.load(open(path, 'r'))
        for shape in json_data['shapes']:
            label = shape['label']
            all_dict[label] = 1
    for key in all_dict:
        print(key)
        # print('aaa')