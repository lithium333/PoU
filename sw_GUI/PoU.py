#!/usr/bin/python3

import sys,os
import time
from time import sleep
from tkinter import *
from tkinter import messagebox
from PIL import Image, ImageTk
import tkinter as tk
import serial
from serial.tools import list_ports as serLP
from multiprocessing import Process, Manager, Value, Array, Pool
import json
import asyncio

# CUSTOM WAIT
def waitUntil(target_ts):
	while(time.time()<target_ts):
		sleep(0.0005) # 1ms resolution

# SERIAL CONNECT	
def ttyConnect():
	global entr_tty
	global tty_obj
	global serTarget
	tty_obj=None
	global lsTTY
	local_stat = 0
	serID=entr_tty.curselection()
	serTarget=lsTTY[serID[0]]
	try:
		tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	except:
		local_stat = 1
		butt_tty.configure(bg="red")
		butt_tty.configure(text="ERROR")
		print("ERROR connecting to "+serTarget)
	if(local_stat==0):
		butt_tty.configure(bg="green")
		butt_tty.configure(text="CONNECTED")
		butt_tty.configure(state=DISABLED)
		entr_tty.configure(state=DISABLED)
		print("CONNECTED to "+serTarget)

def ttySend():
	global entr_byte
	global tty_obj
	global pt
	if(pt!=None):
		flagStop()
	tty_arr = []
	try:
		arr_str=(entr_byte.get()).split(" ")
		for sframe in arr_str:
			tty_arr+=[int(sframe,16)]
		try:
			tty_obj.write(tty_arr)
		except Exception as e:
			messagebox.showerror("Serial ERROR","Exception: "+repr(e),parent=rootW)
	except Exception as e:
		messagebox.showerror("Format ERROR","Exception: "+repr(e),parent=rootW)

def ttyStroboP(): # Strobo wrapper
	global pt
	global serTarget
	global stroboCfg
	global entr_strobo
	global entr_stroboT
	if(pt!=None):
		flagStop()
	tsleep = int(entr_strobo.get())/1000
	coeff = float(entr_stroboT.get())
	pt = Process(target=ttyStrobo, args=(serTarget,tsleep,stroboCfg,coeff))
	pt.start()
	
def ttyStrobo(serTarget,tsleep,stroboCfg,coeff):
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	tty_arr0 = [0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]
	arrcfg=[]
	for litem in stroboCfg:
		valL=litem*0xF+0x60
		arrcfg+=[valL] 
	tty_arr1 = [0xFF]+arrcfg+[0xF3,0x0A]
	tsleepH = tsleep*coeff
	tsleepL = tsleep-tsleepH
	target_ts=time.time()
	while(True):
		tty_obj.write(tty_arr1)
		target_ts+=tsleepH
		waitUntil(target_ts)
		tty_obj.write(tty_arr0)
		target_ts+=tsleepL
		waitUntil(target_ts)

def ttyCseqP(): # Organizer wrapper Loop
	global pt
	global isset_org
	if(pt!=None):
		flagStop()
	pt = Process(target=ttyCseq, args=(serTarget,isset_org))
	pt.start()

def ttyCseq(serTarget,isset_org):
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	target_ts=time.time()
	while(True):
		for istr in isset_org:
			if(istr[0]==1):
				tty_obj.write(istr[1])
			if(istr[0]==2):
				target_ts+=(istr[1]/1000)
				waitUntil(target_ts)

def ttyCseqOnceP(): # Organizer wrapper Once
	global pt
	if(pt!=None):
		flagStop()
	pt = Process(target=ttyCseqOnce, args=(serTarget,isset_org))
	pt.start()

def ttyCseqOnce(serTarget,isset_org):
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	target_ts=time.time()
	for istr in isset_org:
		if(istr[0]==1):
			tty_obj.write(istr[1])
		if(istr[0]==2):
			target_ts+=(istr[1]/1000)
			waitUntil(target_ts)

def ttyQuattroP(): # unDostres4 wrapper
	global pt
	global serTarget
	if(pt!=None):
		flagStop()
	tsleep = 60/float(entr_quattro.get())
	pt = Process(target=ttyQuattro, args=(serTarget,tsleep,))
	pt.start()
	
def ttyQuattro(serTarget,tsleep):
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	tty_arr = [0xFF,0xFC,0x60,0x60,0x60,0x60,0xF3,0x0A]
	target_ts=time.time()
	while(True):
		tty_arr = [0xFF,0xFC,0x6F,0x60,0x60,0x60,0xF3,0x0A]
		tty_obj.write(tty_arr)
		target_ts+=tsleep
		waitUntil(target_ts)
		tty_arr = [0xFF,0xFC,0x60,0x6F,0x60,0x60,0xF3,0x0A]
		tty_obj.write(tty_arr)
		target_ts+=tsleep
		waitUntil(target_ts)
		tty_arr = [0xFF,0xFC,0x60,0x60,0x6F,0x60,0xF3,0x0A]
		tty_obj.write(tty_arr)
		target_ts+=tsleep
		waitUntil(target_ts)
		tty_arr = [0xFF,0xFC,0x6F,0x6F,0x60,0x6F,0xF3,0x0A]
		tty_obj.write(tty_arr)
		target_ts+=tsleep
		waitUntil(target_ts)

def ttyPulseP(): # Pulse wrapper
	global pt
	global serTarget
	global pulseCfg
	if(pt!=None):
		flagStop()
	tsleep = 60/float(entr_pulse.get())
	pt = Process(target=ttyPulse, args=(serTarget,tsleep,pulseCfg))
	pt.start()

def ttyPulse(serTarget,tsleep,pulseCfg):
	target_ts=time.time()
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	tty_arr0 = [0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]
	arrcfg=[]
	for litem in pulseCfg:
		valL=litem*0xF+0x60
		arrcfg+=[valL] 
	tty_arr1 = [0xFF]+arrcfg+[0xF3,0x0A]
	tsleepOn=0.1*tsleep
	tsleepOff=0.9*tsleep
	target_ts+=tsleepOn
	while(True):
		# ON CYCLE
		tty_obj.write(tty_arr1)
		target_ts+=tsleepOn
		waitUntil(target_ts)
		# OFF CYCLE
		tty_obj.write(tty_arr0)
		target_ts+=tsleepOff
		waitUntil(target_ts)

def ttyMultiColorP(): # MultiColor effect wrapper
	global pt
	global serTarget
	if(pt!=None):
		flagStop()
	tsdelay = int(entr_multiTiming.get())/256000 # 256 steps per each color change, time given in ms, delay in seconds (/1000)
	pt = Process(target=ttyMultiColor, args=(serTarget,tsdelay,))
	pt.start()

def ttyMultiColor(serTarget,tsdelay):
	target_ts=time.time()
	import serial
	tty_obj = serial.Serial(serTarget, baudrate=115200, writeTimeout = 0)
	tty_arr0 = [0xFF,0xFC,0x9F,0x9F,0x90,0x90,0x90,0x90,0xF3,0x0A]
	while(True):
		for i in range(0,256): # R FULL, G increasing, B(6,7) OFF
			tty_arr0[4]=0x90+i//16 # G channel MSB
			tty_arr0[5]=0x90+i%16 # G channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)
		for i in range(0,256): # R decreasing, G FULL, B OFF
			tty_arr0[2]=0x90+((255-i)//16) # R channel MSB
			tty_arr0[3]=0x90+((255-i)%16) # R channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)
		for i in range(0,256): # R OFF, G FULL, B increasing
			tty_arr0[6]=0x90+i//16 # B channel MSB
			tty_arr0[7]=0x90+i%16 # B channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)
		for i in range(0,256): # R OFF, G decreasing, B FULL
			tty_arr0[4]=0x90+((255-i)//16) # G channel MSB
			tty_arr0[5]=0x90+((255-i)%16) # G channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)
		for i in range(0,256): # R increasing, G OFF, B FULL
			tty_arr0[2]=0x90+i//16 # R channel MSB
			tty_arr0[3]=0x90+i%16 # R channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)
		for i in range(0,256): # R FULL, G OFF, B decreasing
			tty_arr0[6]=0x90+((255-i)//16) # B channel MSB
			tty_arr0[7]=0x90+((255-i)%16) # B channel LSB
			tty_obj.write(tty_arr0)
			target_ts+=tsdelay
			waitUntil(target_ts)

def ttySetL(arrVal):
	global pt
	if(pt!=None):
		flagStop()
	arrData = arrVal.copy()
	v256=[]
	for idx in range(0, len(arrData)):
		p1=arrData[idx]//16
		p2=arrData[idx]-p1*16
		p1+=0x90
		p2+=0x90
		v256+=[p1,p2]
	try:
		tty_obj.write([0xFF]+v256+[0xF3,0x0A])
	except Exception as e:
		messagebox.showerror("Serial ERROR","Exception: "+repr(e),parent=rootW)

### STOP PROCEDURE ###
def flagStop():
	global pt
	if(pt!=None):
		pt.terminate()
		pt=None
	else:
		print("debug: no subprocess running")
	# NOTE: The leading '0x0A' character is used to force exit from any incomplete previous serial stream
	tty_arr = [0x0A,0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]
	try:
		tty_obj.write(tty_arr)
	except Exception as e:
		messagebox.showerror("Serial ERROR","Exception: "+repr(e),parent=rootW)
	print("debug: STOP")

### WINDOW IS CLOSED ###
def winClose():
	global pt
	if(pt!=None):
		pt.terminate()
		pt=None
	rootW.destroy()

### ### ### MAIN BEGIN ### ### ###

if __name__ == '__main__':

	# Default settings
	global pt
	pt = None
	relpath=os.path.dirname(sys.argv[0])

	# LOAD SETTINGS
	with open(relpath+"/config.json") as f:
	    jdata = json.load(f)

	# LOAD CUSTOM ORGANIZER
	global isset_org
	isset_org = []
	rcnt=0
	try:
		orgpath = relpath+"/scheduler.ls"
		fobj = open(orgpath, "r")
		for orow in fobj:
			rcnt+=1
			oargs = orow.rstrip().split(" ")
			if(oargs[0]=="SEND"):
				seqb = []
				nseq = len(oargs)
				for i in range(1,nseq):
					seqb+=[int(oargs[i],16)]
				sset=(1,seqb)
				isset_org+=[sset]
			elif(oargs[0]=="WAIT"):
				sset=(2,float(oargs[1]))
				isset_org+=[sset]
			else:
				raise Exception("Token not valid")
	except Exception as e:
		messagebox.showerror("Organizer Load ERROR","Row: "+str(rcnt)+"\nException: "+repr(e))

	# MAIN WINDOW
	global rootW
	rootW = tk.Tk()
	imglogo128=relpath+"/logo.png"
	rootW.geometry("640x480")
	rootW.title("Power over UART")
	rootW.configure(bg='#007FFF')
	rootW.protocol("WM_DELETE_WINDOW",  winClose)
	try:
		imgF = Image.open(imglogo128)
		imgO = ImageTk.PhotoImage(imgF)
		imgL = tk.Label(rootW, image = imgO, bd = 0)
		imgL.place(x=256,y=350)
	except Exception as e:
		messagebox.showerror("Logo Load ERROR","Exception: "+repr(e),parent=rootW)


	# SECTION 1.1 : SERIAL
	global lsTTY
	lsTTY = []
	for serOBJ in serLP.comports():
		if(serOBJ.hwid!="n/a"):
			lsTTY.append(serOBJ.device)
	global entr_tty
	entr_tty = tk.Listbox(rootW, selectmode=SINGLE, height=len(lsTTY))
	for seritem in lsTTY:
		entr_tty.insert(END, seritem)
	entr_tty.place(x=20,y=20,h=30,w=175)
	global butt_tty
	butt_tty = tk.Button(rootW,text="CONNECT",bg="#0000FF",fg="white",command=ttyConnect)
	tk.Button(rootW,text="ERROR",bg="#FF0000",fg="white",command=ttyConnect)
	butt_tty.place(x=210,y=20,h=30,w=100)

	# SECTION 1.2 : SET ADDR (BROADCAST!)
	# (((not built)))

	# SECTION 2.1 : SEND BYTE STREAM
	global byte_user
	byte_user = StringVar(rootW, value="FF 61 61 61 61 61 61 F3 0A")
	global entr_byte
	entr_byte = tk.Entry(rootW, textvariable = byte_user)
	entr_byte.place(x=20,y=70,h=30,w=175)
	butt_byte = tk.Button(rootW,text="SEND BYTES",bg="#5F009F",fg="white",command=ttySend)
	butt_byte.place(x=210,y=70,h=30,w=100)

	# SECTION 2.2 A : SEND CUSTOM SEQUENCE LOOP
	butt_cseq = tk.Button(rootW,text="CUST. LOOP",command=ttyCseqP)
	butt_cseq.place(x=340,y=70,h=30,w=90)
	# SECTION 2.2 B : SEND CUSTOM SEQUENCE ONCE
	butt_cseq = tk.Button(rootW,text="CUST. ONCE",command=ttyCseqOnceP)
	butt_cseq.place(x=440,y=70,h=30,w=100)

	# SECTION 3.1 : BPM 1-2-3-4
	global quattro_user
	quattro_user = StringVar(rootW, value="120")
	global entr_quattro
	entr_quattro = tk.Entry(rootW, textvariable = quattro_user)
	entr_quattro.place(x=20,y=120,h=30,w=175)
	butt_quattro = tk.Button(rootW,text="QUATTRO",command=ttyQuattroP,bg="yellow")
	butt_quattro.place(x=210,y=120,h=30,w=100)

	# SECTION 3.2 : BPM Pulse
	global pulseCfg
	pulseCfg = jdata["Pulse"]
	global pulse_user
	pulse_user = StringVar(rootW, value="120")
	global entr_pulse
	entr_pulse = tk.Entry(rootW, textvariable = pulse_user)
	entr_pulse.place(x=340,y=120,h=30,w=175)
	butt_pulse = tk.Button(rootW,text="PULSE",command=ttyPulseP,bg="yellow")
	butt_pulse.place(x=530,y=120,h=30,w=100)

	# SECTION 4.1 : STROBO ms
	global stroboCfg
	stroboCfg = jdata["Strobo"]
	global strobo_user
	strobo_user = StringVar(rootW, value="150")
	global stroboT_user
	stroboT_user = StringVar(rootW, value="0.1")
	global entr_strobo
	entr_strobo = tk.Entry(rootW, textvariable = strobo_user)
	entr_strobo.place(x=20,y=170,h=30,w=90)
	global entr_stroboT
	entr_stroboT = tk.Entry(rootW, textvariable = stroboT_user)
	entr_stroboT.place(x=120,y=170,h=30,w=75)
	butt_strobo = tk.Button(rootW,text="STROBO",command=ttyStroboP,bg="yellow")
	butt_strobo.place(x=210,y=170,h=30,w=100)

	# SECTION 4.2 : MISC COLORS
	butt_miscR = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["R"]),bg="#FF0000")
	butt_miscR.place(x=340,y=170,h=30,w=30)
	butt_miscO = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["O"]),bg="#FF7F00")
	butt_miscO.place(x=375,y=170,h=30,w=30)
	butt_miscY = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["Y"]),bg="#FFFF00")
	butt_miscY.place(x=410,y=170,h=30,w=30)
	butt_miscG = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["G"]),bg="#00FF00")
	butt_miscG.place(x=445,y=170,h=30,w=30)
	butt_miscC = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["C"]),bg="#00FFFF")
	butt_miscC.place(x=480,y=170,h=30,w=30)
	butt_miscB = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["B"]),bg="#0000FF")
	butt_miscB.place(x=515,y=170,h=30,w=30)
	butt_miscV = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["M"]),bg="#FF00FF")
	butt_miscV.place(x=550,y=170,h=30,w=30)
	butt_miscW = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["W"]),bg="#FFFFFF")
	butt_miscW.place(x=585,y=170,h=30,w=30)

	# SECTION 5.1 : MULTICOLOR (ms for a single color change)
	global multiTiming_user
	multiTiming_user = StringVar(rootW, value="500")
	global entr_multiTiming
	entr_multiTiming = tk.Entry(rootW, textvariable = multiTiming_user)
	entr_multiTiming.place(x=20,y=220,h=30,w=175)
	buttMulti = tk.Button(rootW,text="MULTICOLOR",command=ttyMultiColorP,bg="yellow")
	buttMulti.place(x=210,y=220,h=30,w=100)

	# SECTION -1 : STOP
	butt_stop = tk.Button(rootW,text="STOP/CLEAR",command=flagStop,fg='white',bg='red')
	butt_stop.place(x=20,y=320,h=30,w=110)
	if __name__ == '__main__':
		rootW.mainloop()
