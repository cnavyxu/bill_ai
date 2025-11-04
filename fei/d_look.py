import json
if __name__ == "__main__":
    path = '/mnt/e/项目/大模型/finetune.jsonl'
    # json_data = json.load(open(path))
    f = open(path, 'r')
    lines = f.readlines()
    for line in lines:
        json_data = json.loads(line)
        print('aaa')