"""
gui.py 主界面
负责图形化控件处理

"""

from tkinter import *
from tkinter.ttk import *
from config import *


"""导航栏内容"""
NAV_ITEMS = ["主页", "配置", "设置", "更新"]


"""主界面"""
class MainGui(Tk):
    def __init__(self):
        super().__init__()
        self._set_windows_config()
        self._control_windows()
        self._layout_windows()
        self.show_page("主页")

    # 界面配置
    def _set_windows_config(self):
        self.resizable(0,0)
        self.title(GUI_TITLE)
        win_w, win_h = GUI_SIZE

        if GUI_CENTER:
            screen_w = self.winfo_screenwidth()
            screen_h = self.winfo_screenheight()
            pos_x = (screen_w - win_w) // 2
            pos_y = (screen_h - win_h) // 2
            self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        else:
            self.geometry(f"{win_w}x{win_h}")

    # 界面控件
    def _control_windows(self):
        # 左侧导航栏
        self.nav_frame = Frame(self, width=180)
        self.nav_frame.pack_propagate(False)

        self.nav_buttons = {}
        for name in NAV_ITEMS:
            btn = Button(self.nav_frame, text=name,
                         command=lambda n=name: self.show_page(n))
            btn.pack(fill=X, padx=12, pady=6)
            self.nav_buttons[name] = btn

        # 右侧内容区，每个导航项对应一页
        self.content_frame = Frame(self)
        self.pages = {}
        for name in NAV_ITEMS:
            page = Frame(self.content_frame)
            Label(page, text=name, font=("", 20)).pack(pady=30)
            Label(page, text=f"这里是{name}页面").pack()
            self.pages[name] = page

    # 界面布局
    def _layout_windows(self):
        self.nav_frame.pack(side=LEFT, fill=Y)
        self.content_frame.pack(side=LEFT, fill=BOTH, expand=True)

    # 切换页面
    def show_page(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill=BOTH, expand=True)
        for item, btn in self.nav_buttons.items():
            btn.state(["pressed" if item == name else "!pressed"])


if __name__ == "__main__":
    # print(int(GUI_SIZE[1]/2))
    app = MainGui()
    app.mainloop()
