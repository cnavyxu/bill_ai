cd ./env_3.6.8
tar -zxf ./env3.6.8.tar.gz
cd ..
source ./env_3.6.8/bin/activate
which python
pip install --no-index --find-links=./pkg -r ./requirement.txt --disable-pip-version-check
echo "env install finshed"
nohup python ./code/deploy.pyc $1 > ./log.out 2>&1 &
