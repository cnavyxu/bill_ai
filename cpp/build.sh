#!/bin/bash
set -e

echo ">>> Cleaning old build directory.1.."
rm -rf build
mkdir build && cd build

echo ">>> Running CMake configuration..."
cmake ..

echo ">>> Building shared library..."
make -j$(nproc)

cd ..  # 返回项目根目录

echo ">>> Build finished!"
echo ">>> Output file located at: ./src/"
ls -lh ../src/db*.so
