cmake_minimum_required(VERSION 3.16)
project(crocoddyl_probe LANGUAGES CXX)

find_package(crocoddyl REQUIRED)

message(STATUS "crocoddyl_FOUND=${crocoddyl_FOUND}")
message(STATUS "crocoddyl_DIR=${crocoddyl_DIR}")
