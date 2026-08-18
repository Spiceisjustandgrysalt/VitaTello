#include <debugnet.h>
#include <psp2/kernel/processmgr.h>
#include <psp2/kernel/threadmgr.h>
#include <psp2/ctrl.h>

/* Where to send commands. Defaults to a real Tello's access point; override
   for a PC or Vita3K running tools/fake_tello.py with
   cmake -DTELLO_IP=127.0.0.1 -DTELLO_PORT=8889 */
#ifndef ip_server
#define ip_server "192.168.10.1"
#endif
#ifndef port_server
#define port_server 8889
#endif

#define stickDeadzone 10
const float stickMultiplier = (float)101/(128-stickDeadzone);
int rc(int a);

int main()
{
	debugNetInit(ip_server,port_server,DEBUG);
    sceCtrlSetSamplingMode(SCE_CTRL_MODE_ANALOG);
    SceCtrlData ctrl;
    sceKernelDelayThread(5*1000*1000);
	debugNetUDPPrintf("%s","command");
    sceKernelDelayThread(5*1000*1000);
    debugNetUDPPrintf("%s","speed 100");
    sceCtrlPeekBufferPositive(0, &ctrl, 1); //start from real input, so the first pass does not read an uninitialised struct and buttons already held do not count as presses
    do{
        sceKernelDelayThread(100*1000);
        unsigned int previousButtons = ctrl.buttons;
        sceCtrlPeekBufferPositive(0, &ctrl, 1);
        unsigned int pressedButtons = ((previousButtons ^ ctrl.buttons) & ctrl.buttons); //determine which buttons have just been depressed; 1 for pressed, 0 for anything else
        //test one bit at a time, otherwise two buttons pressed in the same sample match nothing and the presses are lost. Most dangerous command first, as only one is sent per pass
        if(pressedButtons & SCE_CTRL_TRIANGLE) debugNetUDPPrintf("%s","emergency");
        else if(pressedButtons & SCE_CTRL_CROSS) debugNetUDPPrintf("%s","takeoff");
        else if(pressedButtons & SCE_CTRL_CIRCLE) debugNetUDPPrintf("%s","land");
        else if(pressedButtons & SCE_CTRL_SELECT) debugNetUDPPrintf("%s","speed 50");
        else if(pressedButtons & SCE_CTRL_START) debugNetUDPPrintf("%s","speed 100");
        else debugNetUDPPrintf("rc %i %i %i %i", rc(ctrl.rx), -1 * rc(ctrl.ry), -1 * rc(ctrl.ly), rc(ctrl.lx));
    }while(1);
    
	debugNetFinish();
	sceKernelExitProcess(0);
	return 0;
}

int rc(int a){
    if(a < 128 + stickDeadzone && a >= 128 - stickDeadzone) return 0;
    if(a < 128) return stickMultiplier * (a - 128 + 1 + stickDeadzone);
    if(a >= 128) return stickMultiplier * (a - 128 - stickDeadzone);
}
