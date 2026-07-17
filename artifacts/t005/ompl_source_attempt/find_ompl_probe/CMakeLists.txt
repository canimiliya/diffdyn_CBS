cmake_minimum_required(VERSION 3.16)
project(ompl_probe LANGUAGES CXX)

find_package(ompl CONFIG REQUIRED)

message(STATUS "ompl_FOUND=${ompl_FOUND}")
message(STATUS "ompl_DIR=${ompl_DIR}")
message(STATUS "ompl_VERSION=${ompl_VERSION}")
