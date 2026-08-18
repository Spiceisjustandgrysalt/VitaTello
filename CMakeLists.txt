cmake_minimum_required(VERSION 3.0)

if(NOT DEFINED CMAKE_TOOLCHAIN_FILE)
    if(DEFINED ENV{VITASDK})
        set(CMAKE_TOOLCHAIN_FILE "$ENV{VITASDK}/share/vita.toolchain.cmake" CACHE PATH "toolchain file")
    else()
        message(FATAL_ERROR "Please define VITASDK to point to your SDK path!")
    endif()
endif()

project(VitaTello)
include("${VITASDK}/share/vita.cmake" REQUIRED)

set(VITA_TITLEID "JAGJ00001")
set(VITA_VERSION  "00.01")

set(CFLAGS "-Wl,-q -Wall -O3")

# Point the build at something other than a real Tello, e.g. tools/fake_tello.py
set(TELLO_IP "192.168.10.1" CACHE STRING "address commands are sent to")
set(TELLO_PORT "8889" CACHE STRING "UDP port commands are sent to")

include_directories(
    third_party/libdebugnet/include/
)

add_executable(${PROJECT_NAME}.elf 
    src/main.c
    third_party/libdebugnet/source/debugnet.c
)
target_compile_options(${PROJECT_NAME}.elf PRIVATE ${CFLAGS})
target_compile_definitions(${PROJECT_NAME}.elf PRIVATE
    ip_server="${TELLO_IP}"
    port_server=${TELLO_PORT}
)

target_link_libraries(${PROJECT_NAME}.elf
        c
	#debugnet
	SceNetCtl_stub
	SceNet_stub
	SceSysmodule_stub
	SceCtrl_stub
	)

vita_create_self(${PROJECT_NAME}.self ${PROJECT_NAME}.elf)
vita_create_vpk(${PROJECT_NAME}.vpk ${VITA_TITLEID} ${PROJECT_NAME}.self
    VERSION ${VITA_VERSION}
	NAME ${PROJECT_NAME}
	FILE sce_sys/icon0.png sce_sys/icon0.png
    FILE sce_sys/livearea/contents/bg.png sce_sys/livearea/contents/bg.png
    FILE sce_sys/livearea/contents/startup.png sce_sys/livearea/contents/startup.png
    FILE sce_sys/livearea/contents/template.xml sce_sys/livearea/contents/template.xml
)
