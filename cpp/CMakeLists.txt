cmake_minimum_required(VERSION 3.0.0)
project(example)
set(PYTHON_EXECUTABLE /root/miniconda3/envs/bill_ai/bin/python)
#find_package(PythonInterp REQUIRED)
#set(PYBIND11_PYTHON_VERSION 3.6.8 CACHE STRING "")
#include_directories(${PYTHON_INCLUDE_DIRS})
FIND_PACKAGE( OpenMP REQUIRED)
if(OPENMP_FOUND)
    message("OPENMP FOUND")
    set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} ${OpenMP_C_FLAGS}")
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${OpenMP_CXX_FLAGS}")
endif()
# pybind11�~H�~E��~T��~I
#find_package(pybind11 CONFIG REQUIRED)

add_subdirectory(pybind11)

pybind11_add_module(db db.cpp)
#add_executable(db db.cpp)
