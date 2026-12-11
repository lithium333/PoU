#!/usr/bin/python3

import sys,os
import time
from time import perf_counter,sleep
from sys import platform
if (platform != "win32"):
	import mido
import serial
from serial.tools import list_ports as serLP
from multiprocessing import Process, Queue
import json

# CUSTOM WAIT
def waitUntil(target_ts):
	while(time.time()<target_ts):
		sleep(0.0005) # 1ms resolution

### UART+MODES PSEUDO-FSM ###
def ilSecondoProcesso(queue_cmd,queue_dat,queue_ret,queue_tty):
	# FSM states : STOP(0), IDLE(1), CUST(3), CUSTLOOP(4), QUATTRO(5), PULSE/STROBO(6), MULTICOLOR(8)
	secondo_dic = {"stop":0,"idle":1,"cust":2,"custloop":3,"quattro":4,"pulse":5,"multicolor":6}
	# FSM queue CMDs : "connect", "send", "switch"
	secondo_run = True
	secondo_mod = 0
	work_tty = None
	midiTarget = None
	secondo_cfg = None
	
	while(secondo_run):
		# STATE: STANDBY, SERIAL OFF
		if(secondo_mod == 0):
			newcom = queue_cmd.get()
			if(newcom == "connect"):
				ser_target = queue_dat.get()
				try:
					work_tty = serial.Serial(ser_target, baudrate=115200, writeTimeout = 0)
				except:
					queue_ret.put(int(-1)) # return FAIL
				if(work_tty != None):
					queue_ret.put(int(0)) # return OK for connection flag
					# Wait 3s for Arduino BootLoader & FW Boot on RESET while connecting through built-in UART CHIP
					sleep(3)
					work_tty.write([0x0A,0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]) # ALL OFF
					sleep(0.1)
					# Blink ALL 100ms
					work_tty.write([0x0A,0xFF,0x6F,0x6F,0x6F,0x6F,0x6F,0x6F,0xF3,0x0A]) # ALL ON 100ms blink
					sleep(0.100)
					work_tty.write([0x0A,0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]) # ALL OFF
					secondo_mod = 1 # GOTO serial waiting LOOP
				else:
					queue_ret.put(int(-1)) # return FAIL
			elif(newcom == "send"):
				queue_tty.get()
			elif(newcom == "switch"):
				queue_dat.get()
		# STATE 1 : IDLE, SERIAL ON	
		elif(secondo_mod == 1):
			while(secondo_mod==1):
				newcom = queue_cmd.get()
				if(newcom == "send"):
					work_dat = queue_tty.get()
					work_tty.write(work_dat)
				elif(newcom == "switch"):
					newmod = queue_dat.get()
					if (newmod[0] in secondo_dic):
						secondo_mod = secondo_dic[newmod[0]]
						secondo_cfg = newmod[1]

		# STATE 2/3 : CUSTOM ONCE/LOOP effect
		elif(secondo_mod == 2 or secondo_mod == 3):
			target_ts=time.time()
			looprun = True
			isset_org = secondo_cfg[0]
			midiMode = secondo_cfg[1]
			beatONcnt=0
			beatOFFcnt=0
			while(looprun):
				for istr in isset_org:
					if(istr[0]==1 and looprun): # WRITE tty INSTR
						work_tty.write(istr[1])
						# Check Queue
						if not queue_cmd.empty():
							newcmd = queue_cmd.get()
							if (newcmd == "switch"):
								newmod = queue_dat.get()
								if (newmod[0] in secondo_dic):
									secondo_mod = secondo_dic[newmod[0]]
									secondo_cfg = newmod[1]
									looprun = False
							elif(newcmd == "beatmidiON"):
								beatONcnt+=1
							elif(newcmd == "beatmidiOFF"):
								beatOFFcnt+=1
						print("custom: writing TTY")
					if(istr[0]==2 and looprun): # WAIT ms INSTR
						target_ts+=(istr[1]/1000)
						# Waiting Block
						veryshorttime = True
						timediff=target_ts-time.time()
						while((veryshorttime or timediff>0) and looprun):
							veryshorttime = False
							if(timediff>0.05): #sleep slice 50ms
								timediff=0.05
							if(timediff>0):
								sleep(timediff)
							# Check Queue
							if not queue_cmd.empty():
								newcmd = queue_cmd.get()
								if (newcmd == "switch"):
									newmod = queue_dat.get()
									if (newmod[0] in secondo_dic):
										secondo_mod = secondo_dic[newmod[0]]
										secondo_cfg = newmod[1]
										looprun = False
								elif(newcmd == "beatmidiON"):
									beatONcnt+=1
								elif(newcmd == "beatmidiOFF"):
									beatOFFcnt+=1
							# Get Next Time Amount
							timediff=target_ts-time.time()
						print("custom: waiting delay")
					if(istr[0]==3 and (midiMode!=0) and looprun): # MIDI beat wait
						midiWait = True
						if(beatONcnt>0 and istr[1]==1):
							midiWait = False
							beatONcnt-=1
						if(beatOFFcnt>0 and istr[1]==0):
							midiWait = False
							beatOFFcnt-=1
						while(midiWait):
							sleep(0.05)
							# Check Queue
							if not queue_cmd.empty():
								newcmd = queue_cmd.get()
								if (newcmd == "switch"):
									newmod = queue_dat.get()
									if (newmod[0] in secondo_dic):
										secondo_mod = secondo_dic[newmod[0]]
										secondo_cfg = newmod[1]
										looprun = False
										midiWait = False
								elif(newcmd == "beatmidiON" and istr[1]==1):
									midiWait = False
								elif(newcmd == "beatmidiOFF" and istr[1]==0):
									midiWait = False
						print("custom: waiting midi Beat")
				# Exit from LOOP if Custom Once
				if(secondo_mod==2):
					if(midiMode!=0):
						queue_ret.put(1)
					looprun = False
					secondo_mod = 1

		# STATE 4 : 1-2-3-4 effect		
		elif(secondo_mod == 4):
			target_ts=time.time()
			tsleep = secondo_cfg
			looprun = True
			tty_arr = [0xFF,0xFC,0x60,0x60,0x60,0x60,0xF3,0x0A]
			tty_arrV = [None,None,None,None]
			tty_arrV[0] = [0xFF,0xFC,0x6F,0x60,0x60,0x60,0xF3,0x0A]
			tty_arrV[1] = [0xFF,0xFC,0x60,0x6F,0x60,0x60,0xF3,0x0A]
			tty_arrV[2] = [0xFF,0xFC,0x60,0x60,0x6F,0x60,0xF3,0x0A]
			tty_arrV[3] = [0xFF,0xFC,0x60,0x60,0x60,0x6F,0xF3,0x0A]
			work_tty.write(tty_arr) # OFF ALL RGBY PWM OUTs
			while(looprun):
				for i in range(0,4):
					if(looprun):
						# Write to TTY and increase target timestamp
						tty_arr = tty_arrV[i]
						work_tty.write(tty_arr)
						target_ts+=tsleep
						# Waiting Block
						veryshorttime = True
						timediff=target_ts-time.time()
						while((veryshorttime or timediff>0) and looprun):
							veryshorttime = False
							if(timediff>0.05): #sleep slice 50ms
								timediff=0.05
							if(timediff>0):
								sleep(timediff)
							# Check Queue
							if not queue_cmd.empty():
								if (queue_cmd.get() == "switch"):
									newmod = queue_dat.get()
									if (newmod[0] in secondo_dic):
										secondo_mod = secondo_dic[newmod[0]]
										secondo_cfg = newmod[1]
										looprun = False
							# Get Next Time Amount
							timediff=target_ts-time.time()

		# STATE 5 : PULSE/STROBO effect
		elif(secondo_mod == 5):
			target_ts=time.time()
			tsleep = secondo_cfg[0]
			pulseCfg = secondo_cfg[1]
			tsleepH = secondo_cfg[2]
			looprun = True
			tty_arr0 = [0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A]
			arrcfg=[]
			for litem in pulseCfg:
				valL=litem*0xF+0x60
				arrcfg+=[valL]
			tty_arr1 = [0xFF]+arrcfg+[0xF3,0x0A]
			tty_arr=tty_arr1
			#tsleepH = tsleep*stroboCoeff
			tsleepL = tsleep-tsleepH
			work_tty.write(tty_arr) # OFF ALL RGBY PWM OUTs
			# Effect MAINLOOP
			while(looprun):
				for i in range(0,2):
					if(looprun):
						# TH or TL phase
						if(i==0):
							tty_arr=tty_arr1
							tsleep=tsleepH
						else:
							tty_arr=tty_arr0
							tsleep=tsleepL
						# Write to TTY and increase target timestamp
						work_tty.write(tty_arr)
						target_ts+=tsleep
						# Waiting Block
						veryshorttime = True
						timediff=target_ts-time.time()
						while((veryshorttime or timediff>0) and looprun):
							veryshorttime = False
							if(timediff>0.05): #sleep slice 50ms
								timediff=0.05
							if(timediff>0):
								sleep(timediff)
							# Check Queue
							if not queue_cmd.empty():
								if (queue_cmd.get() == "switch"):
									newmod = queue_dat.get()
									if (newmod[0] in secondo_dic):
										secondo_mod = secondo_dic[newmod[0]]
										secondo_cfg = newmod[1]
										looprun = False
							# Get Next Time Amount
							timediff=target_ts-time.time()
		# STATE 6 : MULTICOLOR effect
		elif(secondo_mod == 6):
			target_ts=time.time()
			looprun = True
			tsdelay = secondo_cfg
			tty_arr0 = [0xFF,0xFC,0x9F,0x9F,0x90,0x90,0x90,0x90,0xF3,0x0A]
			while(looprun):
				for cap_i in range(0,6):
					if (looprun):
						for i in range(0,256):
							if(looprun):
								if(cap_i==0):
									# R FULL, G increasing, B OFF
									tty_arr0[4]=0x90+i//16 # G channel MSB
									tty_arr0[5]=0x90+i%16 # G channel LSB
								if(cap_i==1):
									# R decreasing, G FULL, B OFF
									tty_arr0[2]=0x90+((255-i)//16) # R channel MSB
									tty_arr0[3]=0x90+((255-i)%16) # R channel LSB
								if(cap_i==2):
									# R OFF, G FULL, B increasing
									tty_arr0[6]=0x90+i//16 # B channel MSB
									tty_arr0[7]=0x90+i%16 # B channel LSB
								if(cap_i==3):
									# R OFF, G decreasing, B FULL
									tty_arr0[4]=0x90+((255-i)//16) # G channel MSB
									tty_arr0[5]=0x90+((255-i)%16) # G channel LSB
								if(cap_i==4):
									# R increasing, G OFF, B FULL
									tty_arr0[2]=0x90+i//16 # R channel MSB
									tty_arr0[3]=0x90+i%16 # R channel LSB
								if(cap_i==5):
									# R FULL, G OFF, B decreasing
									tty_arr0[6]=0x90+((255-i)//16) # B channel MSB
									tty_arr0[7]=0x90+((255-i)%16) # B channel LSB
								# Write to TTY and increase target timestamp
								work_tty.write(tty_arr0)
								target_ts+=tsdelay
								# Waiting Block
								veryshorttime = True
								timediff=target_ts-time.time()
								while((veryshorttime or timediff>0) and looprun):
									veryshorttime = False
									if(timediff>0.05): #sleep slice 50ms
										timediff=0.05
									if(timediff>0):
										sleep(timediff)
									# Check Queue
									if not queue_cmd.empty():
										if (queue_cmd.get() == "switch"):
											newmod = queue_dat.get()
											if (newmod[0] in secondo_dic):
												secondo_mod = secondo_dic[newmod[0]]
												secondo_cfg = newmod[1]
												looprun = False
									# Get Next Time Amount
									timediff=target_ts-time.time()

		else:
			secondo_mod=0

### PROCESS : MIDI LISTENER (ALL 16 MIDI CHs -> 0xFF BRD PoU ; Note N* -> PWM OUT*) ###
def midiP(queueCmd,queueRet,queueSer,midiTarget,midiMode):
	retVal=0
	if(platform=="win32"):
		mid_in_port = None
		retVal=-1
	else:
		try:
			midi_in_port = mido.open_input(midiTarget)
		except:
			retVal=-1
	queueRet.put(retVal)
	# MIDI LISTENER LOOP IF SUCCESS
	if(retVal==0):
		while(True):
			midi_command = midi_in_port.receive()
			print(midi_command)
			if(midi_command.type == "note_on"):
				luce = midi_command.note
				if luce in range(0,6):
					if(midi_command.velocity > 0):
						if(midiMode==0): # MODE 0 MIDI STANDARD
							tty_arr = [0xFF] + luce*[0xFC] + [0x6F] + [0xF3,0x0A]
							queueCmd.put("send")
							queueSer.put(tty_arr)
							print("midiP: sending tty")
						else: # MODE 1-2 MIDI CUUST/CUSTLOOP
							queueCmd.put("beatmidiON")
							print("midiP: sending beat to custom")
					else:
						if(midiMode==0): # MODE 0 MIDI STANDARD
							tty_arr = [0xFF] + luce*[0xFC] + [0x60] + [0xF3,0x0A]
							queueCmd.put("send")
							queueSer.put(tty_arr)
							print("midiP: sending tty")
						else: # MODE 1-2 MIDI CUUST/CUSTLOOP
							queueCmd.put("beatmidiOFF")
							print("midiP: sending beat to custom")
				if not queueRet.empty():
					if (queueRet.get()==1 and midiMode==1):
						print("midiP: sending beat to custom UNUSED from now")


### ### ### ONLY MAIN PROCESS BEGIN ### ### ###

if __name__ == '__main__':

	from tkinter import *
	from tkinter import messagebox
	from PIL import Image, ImageTk
	import tkinter as tk

	### SERIAL CONNECT ###
	def ttyConnect():
		global entr_tty
		global serTarget
		global queue_tty
		global pt_tty
		global lsTTY
		global queue_cmd
		global queue_dat
		global queue_ret
		local_stat = 0
		serID=entr_tty.curselection()
		serTarget=lsTTY[serID[0]]
		queue_cmd.put("connect")
		queue_dat.put(serTarget)
		if(queue_ret.get()==0):
			butt_tty.configure(bg="green")
			butt_tty.configure(text="CONNECTED")
			butt_tty.configure(state=DISABLED)
			entr_tty.configure(state=DISABLED)
			print("CONNECTED to "+serTarget)
		else:
			butt_tty.configure(bg="red")
			butt_tty.configure(text="ERROR")
			print("ERROR connecting to "+serTarget)

	### TTY SEND CUSTOM BYTEs ### 
	def ttySend():
		global entr_byte
		global pt
		global queue_cmd, queue_dat, queue_tty
		if(pt!=None):
			flagStop()
		tty_arr = []
		try:
			arr_str=(entr_byte.get()).split(" ")
			for sframe in arr_str:
				tty_arr+=[int(sframe,16)]
			queue_cmd.put("switch")
			queue_dat.put(("idle",None))
			queue_cmd.put("send")
			queue_tty.put(tty_arr)
		except Exception as e:
			messagebox.showerror("Format ERROR","Exception: "+repr(e),parent=rootW)

	### MIDI START WRAPPER ###
	def midiStart():
		global butt_midi,entr_midi,cboxCust
		global lsMIDI
		global pt
		global queue_cmd
		global queue_dat
		midiID = entr_midi.curselection()[0]
		midiTarget = lsMIDI[midiID]
		if(pt!=None):
			flagStop()
		midiMode = cboxCust.get()
		pt = Process(target=midiP, args=(queue_cmd,queue_ret,queue_tty,midiTarget,midiMode))
		pt.start()
		queue_cmd.put("switch")
		if(midiMode==0):
			queue_dat.put(("idle",None)) # MODE 0 : midi no-cust (pulse)
		else:
			global isset_orgV, entr_cust
			curCustID = entr_cust.curselection()[0]
			if(midiMode==2):
				queue_dat.put(("custloop",(isset_orgV[curCustID],1))) # MODE 1 : cust-midi once
			else:
				queue_dat.put(("cust",(isset_orgV[curCustID],1))) # MODE 2 : cust-midi loop
		if (queue_ret.get()==0):
			butt_midi.configure(bg="green")
			butt_midi.configure(text="MIDI ON")
			butt_midi.configure(state=DISABLED)
		else:
			butt_midi.configure(bg="red")
			butt_midi.configure(text="MIDI ERR")

	### CUSTOM FIXED COLOR (BROADCAST: 0xFF) ###
	def ttySetL(arrVal):
		global pt
		global queue_cmd
		global queue_tty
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
			queue_cmd.put("switch")
			queue_dat.put(("idle",None))
			queue_cmd.put("send")
			queue_tty.put([0xFF]+v256+[0xF3,0x0A])
		except Exception as e:
			messagebox.showerror("Serial ERROR","Exception: "+repr(e),parent=rootW)

	### START CUSTOM SEQ/LOOP ###
	def effectCseq(looping):
		global pt
		global queue_cmd, queue_dat
		global isset_orgV, entr_cust
		if(pt!=None):
			flagStop()
		curCustID = entr_cust.curselection()[0]
		queue_cmd.put("switch")
		if(looping):
			queue_dat.put(("custloop",(isset_orgV[curCustID],0)))
		else:
			queue_dat.put(("cust",(isset_orgV[curCustID],0)))
	### START 1-2-3-4 LOOP ###
	def effectQuattro(): # unDosTres4 wrapper
		global pt
		global queue_cmd,queue_dat
		global pulse_user
		if(pt!=None):
			flagStop()
		tpbm = float(pulse_user.get())
		if(tpbm>1000):
			tpbm = 1000
		if(tpbm<30):
			tpbm = 30
		pulse_user.set(tpbm)
		tsleep = 60/tpbm
		queue_cmd.put("switch")
		queue_dat.put(("quattro",tsleep))

	### START PULSE LOOP ###
	def effectPulse(): # Pulse wrapper
		global pt
		global queue_cmd,queue_dat
		global pulse_user,pulseCfg
		if(pt!=None):
			flagStop()
		tpbm = float(pulse_user.get())
		if(tpbm>1000):
			tpbm = 1000
		if(tpbm<30):
			tpbm = 30
		pulse_user.set(tpbm)
		tsleep = 60/tpbm
		queue_cmd.put("switch")
		queue_dat.put(("pulse",(tsleep,pulseCfg,tsleep/10)))

	### START STROBO LOOP ###
	def effectStrobo(): # Strobo wrapper
		global pt
		global strobo_user,stroboT_user,stroboCfg
		global queue_cmd,queue_dat
		if(pt!=None):
			flagStop()
		tsleep = int(strobo_user.get())
		if(tsleep>500):
			tsleep=500
		if(tsleep<30):
			tsleep=30
		strobo_user.set(tsleep)
		tsleepSec = float(tsleep)/1000
		coeff = int(stroboT_user.get())
		if(coeff>25):
			coeff=25
		if(coeff<5):
			coeff=5
		stroboT_user.set(coeff)
		coeffSec = float(coeff)/1000
		queue_cmd.put("switch")
		queue_dat.put(("pulse",(tsleepSec,pulseCfg,coeffSec)))

	### START MULTICOLOR LOOP ###
	def effectMultiColor(): # MultiColor effect wrapper
		global pt
		global queue_cmd, queue_dat
		if(pt!=None):
			flagStop()
		tsdelay = float(entr_multiTiming.get())/256000 # 256 steps per each color change, time given in ms, delay in seconds (/1000)
		queue_cmd.put("switch")
		queue_dat.put(("multicolor",tsdelay))

	### STOP PROCEDURE ###
	def flagStop():
		global pt
		global pt_tty
		global queue_cmd,queue_dat,queue_tty
		global butt_midi
		print("\ndebug: STOP")
		if(pt!=None):
			pt.terminate()
			pt=None
			butt_midi.configure(bg="red")
			butt_midi.configure(text="MIDI OFF")
			butt_midi.configure(state=NORMAL)
			print("debug: subprocess stopped")
		else:
			print("debug: no subprocess running")
		# NOTE: The leading '0x0A' character is used to force exit from any incomplete previous serial stream
		queue_cmd.put("switch")
		queue_dat.put(("idle",None))
		queue_cmd.put("send")
		queue_tty.put([0x0A,0xFF,0x60,0x60,0x60,0x60,0x60,0x60,0xF3,0x0A])

	### WINDOW IS CLOSED ###
	def winClose():
		global pt
		global pt_tty
		if(pt!=None):
			pt.terminate()
			pt=None
		if(pt_tty!=None):
			pt_tty.terminate()
			pt_tty=None
		rootW.destroy()

	# Default settings
	global pt
	global pt_tty
	global queue_cmd, queue_dat, queue_ret, queue_tty
	queue_cmd = Queue()
	queue_dat = Queue()
	queue_ret = Queue()
	queue_tty = Queue()
	pt = None
	pt_tty = None
	relpath=""
	if(platform!="win32"):
		relpath = os.path.dirname(sys.argv[0]) + "/"

	# SPAWN AUX PROCESS
	pt_tty = Process(target=ilSecondoProcesso, args=(queue_cmd, queue_dat, queue_ret, queue_tty))
	pt_tty.start()

	# LOAD SETTINGS
	with open(relpath+"config.json") as f:
	    jdata = json.load(f)

	# LOAD CUSTOM ORGANIZER
	global isset_orgV
	lsCustFiles = os.listdir(relpath+"custschd")
	#isset_org = []
	isset_orgV=[]
	#rcnt=0
	for curFileName in lsCustFiles:
		try:
			orgpath = relpath+"/custschd/"+curFileName
			isset_org = []
			rcnt=0
			#orgpath = relpath+"scheduler.ls"
			fobj = open(orgpath, "r")
			for orow in fobj:
				rcnt+=1
				oargs = orow.rstrip().split(" ")
				if(oargs[0]=="SEND"): # SEND DATA ON PoU instruction
					seqb = []
					nseq = len(oargs)
					for i in range(1,nseq):
						seqb+=[int(oargs[i],16)]
					sset=(1,seqb)
					isset_org+=[sset]
				elif(oargs[0]=="WAIT"): # WAIT TIME ms instruction
					sset=(2,float(oargs[1]))
					isset_org+=[sset]
				elif(oargs[0]=="BEATON"): # WAIT BPM STROKE ON (MIDI only, else ignored)
					sset=(3,1)
					isset_org+=[sset]
				elif(oargs[0]=="BEATOFF"): # WAIT BPM STROKE ON (MIDI only, else ignored)
					sset=(3,0)
					isset_org+=[sset]
				else:
					raise Exception("Token not valid")
			isset_orgV.append(isset_org)
		except Exception as e:
			messagebox.showerror("Organizer Load ERROR","File:"+curFileName+"\nRow: "+str(rcnt)+"\nException: "+repr(e))

	# MAIN WINDOW
	global rootW
	rootW = tk.Tk()
	imglogo128=relpath+"logo.png"
	rootW.geometry("640x480")
	rootW.title("Power over UART v2")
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
	entr_tty = tk.Listbox(rootW, selectmode=SINGLE, exportselection=False, height=len(lsTTY))
	for seritem in lsTTY:
		entr_tty.insert(END, seritem)
	entr_tty.place(x=20,y=20,h=40,w=160)
	scr_tty = tk.Scrollbar(rootW)
	scr_tty.place(x=180,y=20,h=40,w=15)
	entr_tty.config(yscrollcommand = scr_tty.set)
	scr_tty.config(command = entr_tty.yview)
	global butt_tty
	butt_tty = tk.Button(rootW,text="CONNECT",bg="#0000FF",fg="white",command=ttyConnect)
	butt_tty.place(x=210,y=20,h=40,w=100)

	# SECTION 1.2 : MIDI NAME
	global lsMIDI
	if(platform=="win32"):
		lsMIDI = []
	else:
		# open virtual port and get all ports
		bridgeMidi = mido.open_ioport('PoU_MIDI_Bridge',virtual=True,callback=lambda loopmsg: bridgeMidi.send(loopmsg))
		lsMIDI = mido.get_input_names()
	global entr_midi
	entr_midi = tk.Listbox(rootW, selectmode=SINGLE, exportselection=False, height=len(lsMIDI))
	for midiitem in lsMIDI:
		entr_midi.insert(END, midiitem)
	entr_midi.place(x=340,y=20,h=40,w=265)
	scr_midi = tk.Scrollbar(rootW)
	scr_midi.place(x=605,y=20,h=40,w=15)
	entr_midi.config(yscrollcommand = scr_midi.set)
	scr_midi.config(command = entr_midi.yview)

	# SECTION 2.1 : SEND BYTE STREAM
	global byte_user
	byte_user = StringVar(rootW, value="FF 61 61 61 61 61 61 F3 0A")
	global entr_byte
	entr_byte = tk.Entry(rootW, textvariable = byte_user, exportselection=False)
	entr_byte.place(x=20,y=80,h=30,w=175)
	butt_byte = tk.Button(rootW,text="SEND BYTES",bg="#5F009F",fg="white",command=ttySend)
	butt_byte.place(x=210,y=80,h=30,w=100)

	# SECTION 2.2 : MIDI BUTTON & CUST-MIDI CHECKBOX
	butt_midi = tk.Button(rootW,text="ATTACH MIDI",bg="#0000FF",fg="white",command=midiStart)
	butt_midi.place(x=340,y=80,h=30,w=100)
	global cboxCust
	cboxCust = tk.IntVar()
	check_cust1 = tk.Checkbutton(rootW, text='Cust',variable=cboxCust, onvalue=1, offvalue=0, bg="#0000FF")
	check_cust2 = tk.Checkbutton(rootW, text='CustLoop',variable=cboxCust, onvalue=2, offvalue=0, bg="#0000FF")
	check_cust1.place(x=455,y=80,h=30,w=60)
	check_cust2.place(x=530,y=80,h=30,w=90)

	# SECTION 3.1 : BPM Pulse/1-2-3-4
	global pulse_user
	pulseCfg = jdata["Pulse"]
	(tk.Label(text = "BPM", bg='#007FFF')).place(x=67,y=135,h=30)
	pulse_user = StringVar(rootW, value="120")
	entr_pulse = tk.Entry(rootW, textvariable = pulse_user, exportselection=False)
	entr_pulse.place(x=20,y=135,h=30,w=45)
	butt_pulse = tk.Button(rootW,text="PULSE",command=effectPulse,bg="yellow")
	butt_pulse.place(x=120,y=135,h=30,w=75)
	butt_quattro = tk.Button(rootW,text="QUATTRO",command=effectQuattro,bg="yellow")
	butt_quattro.place(x=210,y=135,h=30,w=100)

	# SECTION 3.2 : CUSTOM SEQ FILE SELECTION
	global entr_cust
	entr_cust = tk.Listbox(rootW, selectmode=SINGLE, exportselection=False, height=len(lsMIDI))
	for custFile in lsCustFiles:
		entr_cust.insert(END, custFile)
	entr_cust.place(x=340,y=130,h=40,w=265)
	scr_cust = tk.Scrollbar(rootW)
	scr_cust.place(x=605,y=130,h=40,w=15)
	entr_cust.config(yscrollcommand = scr_cust.set)
	scr_cust.config(command = entr_cust.yview)

	# SECTION 4.1 : STROBO ms
	global stroboCfg
	stroboCfg = jdata["Strobo"]
	global strobo_user, stroboT_user
	(tk.Label(text = "T[ms]", bg='#007FFF')).place(x=67,y=190,h=30)
	(tk.Label(text = "Ton", bg='#007FFF')).place(x=167,y=190,h=30)
	strobo_user = StringVar(rootW, value="100")
	stroboT_user = StringVar(rootW, value="20")
	entr_strobo = tk.Entry(rootW, textvariable = strobo_user, exportselection=False)
	entr_strobo.place(x=20,y=190,h=30,w=45)
	global entr_stroboT
	entr_stroboT = tk.Entry(rootW, textvariable = stroboT_user, exportselection=False)
	entr_stroboT.place(x=120,y=190,h=30,w=45)
	butt_strobo = tk.Button(rootW,text="STROBO",command=effectStrobo,bg="yellow")
	butt_strobo.place(x=210,y=190,h=30,w=100)

	# SECTION 4.2 A : SEND CUSTOM SEQUENCE LOOP
	butt_cseq = tk.Button(rootW,text="CUST. LOOP",command=lambda: effectCseq(True))
	butt_cseq.place(x=340,y=190,h=30,w=100)
	# SECTION 4.2 B : SEND CUSTOM SEQUENCE ONCE
	butt_cseq = tk.Button(rootW,text="CUST. ONCE",command=lambda: effectCseq(False))
	butt_cseq.place(x=455,y=190,h=30,w=100)

	# SECTION 5.1 : MULTICOLOR (ms for a single color change)
	global multiTiming_user
	multiTiming_user = StringVar(rootW, value="500")
	entr_multiTiming = tk.Entry(rootW, textvariable = multiTiming_user, exportselection=False)
	entr_multiTiming.place(x=20,y=240,h=30,w=175)
	buttMulti = tk.Button(rootW,text="MULTICOLOR",command=effectMultiColor,bg="yellow")
	buttMulti.place(x=210,y=240,h=30,w=100)

	# SECTION 5.2 : MISC COLORS
	butt_miscR = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["R"]),bg="#FF0000")
	butt_miscR.place(x=340,y=240,h=30,w=30)
	butt_miscO = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["O"]),bg="#FF7F00")
	butt_miscO.place(x=375,y=240,h=30,w=30)
	butt_miscY = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["Y"]),bg="#FFFF00")
	butt_miscY.place(x=410,y=240,h=30,w=30)
	butt_miscG = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["G"]),bg="#00FF00")
	butt_miscG.place(x=445,y=240,h=30,w=30)
	butt_miscC = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["C"]),bg="#00FFFF")
	butt_miscC.place(x=480,y=240,h=30,w=30)
	butt_miscB = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["B"]),bg="#0000FF")
	butt_miscB.place(x=515,y=240,h=30,w=30)
	butt_miscV = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["M"]),bg="#FF00FF")
	butt_miscV.place(x=550,y=240,h=30,w=30)
	butt_miscW = tk.Button(rootW,command=lambda: ttySetL(jdata["RGBmap"]["W"]),bg="#FFFFFF")
	butt_miscW.place(x=585,y=240,h=30,w=30)

	# SECTION -1 : STOP
	butt_stop = tk.Button(rootW,text="STOP/CLEAR",command=flagStop,fg='white',bg='red')
	butt_stop.place(x=20,y=320,h=30,w=100)
	
	# SHOW GUI
	rootW.mainloop()
