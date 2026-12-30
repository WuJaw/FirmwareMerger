#标准模块
import os
import tkinter
import time
import sys
from tkinter import messagebox
from tkinter import filedialog   #导入tkinter文件模块
from tkinter import ttk          #导入内部包

import threading
from tkinter.ttk import Treeview

import binascii
import ctypes
import inspect
from tqdm import tqdm
import shutil

import time  # 引入time模块
 




#程序从此处开始运行
#用户进入界面
class App:
    #####################主要函数执行
    def __init__(self):
        '''函数：主要运行程序''' 
        
        self.bg = 'white'
        self.dialogBg = 'white'
        self.th=''
        self.DisplayData=[]
        self.Break_TCP=0
        
        self.root = tkinter.Tk()               #创建一个主界面
        self.root.title('bin 文件合并工具')   #修改主窗口的名字
        self.root.geometry('1000x500')         #指定主窗口的大小 宽和长
        
        self.root.minsize(500, 250)   # 最小尺寸
        self.root.maxsize(500, 250)   # 最大尺寸
        self.RunState=tkinter.StringVar()
        self.RunState.set('-----')             #状态显示

        self.RunProgress=tkinter.StringVar()   #状态显示
        self.RunProgress.set('-----')
        
        self.register()                        #参数配置 

        self.root.mainloop()             #进入主事循环  

    def register(self):
        '''函数：创建登录界面'''
        self.frame = tkinter.Frame(self.root,height = 500,width = 501,bg = self.bg, relief = "ridge", bd = 2)
        self.frame.place(x=0,y=0)
        #创建显示bootloader路径参数
        self.var_bootloader_file_path = tkinter.StringVar()   
        self.var_bootloader_file_path.set('')
        self.var_bootloader_path = ''
        #创建显示app路径
        self.var_app_file_path = tkinter.StringVar()
        self.var_app_file_path.set('')
        self.var_app_path = ''
        #界面调整参数
        xx=10
        yy=30
        Font_and_size=(' 微软雅黑', 12)
        #登录提示标签
        self.Label_register_1 = tkinter.Label(self.frame, text='          固件1:',  bg=self.bg, font=Font_and_size, width=15)    
        self.Label_register_1.place(x=xx,y=1*yy)
        self.Label_register_2 = tkinter.Label(self.frame, text='          固件2:',  bg=self.bg, font=Font_and_size, width=15)   
        self.Label_register_2.place(x=xx,y=2*yy)
        self.Label_register_3 = tkinter.Label(self.frame, text='固件相对偏移(h):',  bg=self.bg, font=Font_and_size, width=15)    
        self.Label_register_3.place(x=xx,y=3*yy)

        self.Label_register_4 = tkinter.Label(self.frame, text='       合并名称:',  bg=self.bg, font=Font_and_size, width=15)    
        self.Label_register_4.place(x=xx,y=4*yy)   
        self.Label_register_5 = tkinter.Label(self.frame, text='合并名称为空，自动生成合并名称，格式(固件1_固件2_时间戳.bin)',  bg=self.bg, font=(' 微软雅黑', 10), width=60)    
        self.Label_register_5.place(x=xx,y=5*yy)       
        xx=150
        #登录文本输入
        self.Entry_register_1 = tkinter.Entry(self.frame, show=None, font=(' 微软雅黑', 10) ,width=26, textvariable=self.var_bootloader_file_path, bg=self.dialogBg, state='disable')   #bootloader文件地址
        self.Entry_register_1.place(x=xx,y=1*yy)

        self.Entry_register_2 = tkinter.Entry(self.frame, show=None, font=(' 微软雅黑', 10) ,width=26,textvariable=self.var_app_file_path,bg=self.dialogBg, state='disable')   #app文件地址
        self.Entry_register_2.place(x=xx,y=2*yy) 


        #固件相对偏移
        self.Entry_register_3 = tkinter.Entry(self.frame, show=None, font=(' 微软雅黑', 10) ,width=26, bg=self.dialogBg)   
        self.Entry_register_3.place(x=xx,y=3*yy) 
        self.Entry_register_3.insert(0,'0000C000')  
        #合并名称
        self.Entry_register_4 = tkinter.Entry(self.frame, show=None, font=(' 微软雅黑', 10) ,width=26, bg=self.dialogBg)   
        self.Entry_register_4.place(x=xx,y=4*yy)
        self.Entry_register_4.insert(0,'')   
        #文件选择按钮
        self.Button_register_1 = tkinter.Button(self.frame,text="打开文件",bg=self.dialogBg,command=lambda :self.open_file_path('b') ,font=(' 微软雅黑', 10), fg = "black")            #文件选择按钮
        self.Button_register_1.place(x=xx+250,y=1*yy)

        #文件选择按钮
        self.Button_register_2 = tkinter.Button(self.frame,text="打开文件",bg=self.dialogBg,command=lambda :self.open_file_path('a') ,font=(' 微软雅黑', 10), fg = "black")            #文件选择按钮
        self.Button_register_2.place(x=xx+250,y=2*yy)

        #运行脚本
        self.Button_register_5 = tkinter.Button(self.frame, text='合并',bg=self.dialogBg,height = 2, width = 15, command=self.Merger, font=Font_and_size, fg = "black")
        self.Button_register_5.place(x=80+100,y=6*yy)

    ###############文件选择按钮回调函数###############   
    def open_file_path(self, case):
        V_flag = 0   #存储路径中 "." 的标志
        '''文件选择按钮  执行程序'''
        try: 
            self.file_path=filedialog.askopenfilename(filetypes=[('BIN', '*.bin'), ('All Files', '*')])    #获取文件路径
            
            length=len(self.file_path)
            for i in range(length):
                if(self.file_path[length-1-i] == '/'):
                    V_flag=length-i
                    break

            if(case == 'b'):
                self.var_bootloader_path = self.file_path
                self.var_bootloader_file_path.set(self.file_path[V_flag:length])
            elif(case == 'a'):
                self.var_app_path = self.file_path
                self.var_app_file_path.set(self.file_path[V_flag:length])
        except:
            print("文件获取失败")


    ###############bin生成回调函数###############            
    def Merger(self):
        
        flag = 0

        try:  
            error = 0

            mergerName = ""

            if(self.var_bootloader_path == ''):  #bootloader 地址为空
                messagebox.showerror('错误','固件1 文件路径错误，请检查')
                error = 1

            
            if(self.var_app_path == ''):        #app 地址为空
                messagebox.showerror('错误','固件2 文件路径错误，请检查')
                error = 1

            if(error):
                return
                
            if(self.Entry_register_3.get() == ''):                     
                messagebox.showerror('错误','固件相对偏移值不正确，请检查')
                error = 1
            else:   
                #检测偏移量是否小于固件1大小
                fp = open(self.var_bootloader_path,'rb') 
                fsize = len(fp.read())
                fp.close()
                if fsize == 0:
                    messagebox.showerror('错误','固件1 文件不能为空')
                    error = 1
                if(fsize > int(self.Entry_register_3.get(), 16)):
                    messagebox.showerror('错误','固件相对偏移值小于固件1大小，请检查')
                    error = 1
            #合并名称
            if(self.Entry_register_4.get()):
                mergerName = self.Entry_register_4.get()
                if(mergerName.find('.bin') == -1):
                    mergerName += '.bin'
            else:

                #生成一个合并名称，format：固件1_固件2_时间戳_bin
                bootName = self.var_bootloader_file_path.get()

                appName = self.var_app_file_path.get()

                EOF = 0

                length=len(bootName)

                for i in range(length):
                    if(bootName[length-1-i] == '.'):
                        EOF=length - i - 1
                        break

                bootName = self.var_bootloader_file_path.get()[0:EOF]

                print("bootName", bootName)

                EOF = 0

                length=len(appName)

                for i in range(length):
                    if(appName[length-1-i] == '.'):
                        EOF=length - i - 1
                        break

                appName = self.var_app_file_path.get()[0:EOF]
                
                print("appName", appName)

                ticks = time.time()

                print("当前时间戳为:", int(ticks))

                mergerName = bootName + '_' + appName + '_' + str(int(ticks)) + ".bin"

                print("mergerNmae:",mergerName)

            if(error):
                return

            if os.path.exists(mergerName):
                if os.path.samefile(mergerName, self.var_bootloader_path) or os.path.samefile(mergerName, self.var_app_path):
                    messagebox.showerror('错误','合并名称不能与输入固件相同')
                    return

            flag = 1 #文件操作
            #先创建一个文件以二进制打开
            fp = open(mergerName,'wb') 
            #1.填充固件相对偏移
            metadata = bytearray(b'\xFF' * int(self.Entry_register_3.get(), 16))
            fp.write(metadata)

            #2.填充bootloader文件到合并文件头部覆写
            fp.seek(0, 0)
            bootfp = open(self.var_bootloader_path,'rb') 
            fp.write(bootfp.read())
            bootfp.close()

            #3.填充app文件到合并文件结尾
            fp.seek(0, 2)
            appfp = open(self.var_app_path,'rb') 
            fp.write(appfp.read())
            appfp.close()
            fp.close()
            flag = 0 #文件操作END
            # shutil.copyfile(self.var_bootloader_path, mergerNmae)  #hello.txt内容复制给hello2.txt

            print('文件合并成功，文件名', mergerName)
            if(messagebox.askokcancel('成功','文件合并成功，文件名' + mergerName +"，是否需要打开合并文件所在文件夹？")):
                rootPath = os.getcwd()
                os.system('explorer.exe /n, ' +  rootPath )
        except:
            if (flag):
                messagebox.showerror('错误','合并名称中包含错误符号，/\:?*<>|')
            else:
                messagebox.showerror('错误','参数设置有误，请检查')
            
app=App()       #对象实例化



















