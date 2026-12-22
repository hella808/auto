import os,sys,tkinter as tk
from tkinter import messagebox
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'AX_TEAM_AX.zip'))
try:
    from app import main
    main()
except Exception as error:
    messagebox.showerror('AX_TEAM_AX', str(error))
    raise
