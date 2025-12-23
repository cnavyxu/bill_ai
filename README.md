# 后台运行
nohup ./main 3266 > logs/main.log 2>&1 &
# 导出依赖
pip freeze > requirements.txt

