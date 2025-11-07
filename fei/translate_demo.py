import os
import requests
import pandas as pd
# tmp_p = [
#     {
#         "needTransKey": "BANKCODE",
#         "needTransValue": "中国银行",
#         "transList": [
#             {
#                 "key": "中国银行1",
#                 "value": "103"
#             },
#             {
#                 "key": "农业银行1",
#                 "value": "104"
#             }
#         ]
#     }
# ]

def compose_input(cccc1, cccc2):
    cccc1 = cccc1.values
    cccc2 = cccc2.values
    res = []
    tmp = {
        "needTransKey": "BANKCODE",
        "needTransValue": "中国银行",
        "transList": []
    }
    for i in range(cccc1.shape[0]):
        tmp['transList'].append({'key': cccc2[i], 'value': cccc1[i]})
    res.append(tmp)
    return res


if __name__ == '__main__':

    url = "http://10.60.44.235:3222/v1/error_correction"
    headers = {}

    csv_path = '/mnt/e/项目/融资合同/demo/banklocations.csv'
    # 读取CSV文件
    df = pd.read_csv(csv_path)

    # 访问特定列
    ccc1 = df['CODE']
    ccc2 = df['NAME']
    payload = compose_input(ccc1, ccc2)
    # payload = {}
    response = requests.request("POST", url, headers=headers, json=payload)

    print(response.text)