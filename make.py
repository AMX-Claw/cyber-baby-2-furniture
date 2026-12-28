# 画角度尺、每件家具的空框，拼好要贴给生图模型的整段话。角度跟游戏里的屋子一致：俯 30 度、转 45 度，一格 10 厘米。
#   python3 make.py                    全部重出一遍（改了 rules.md、styles/ 或下面的 ITEMS 以后跑）
#   python3 make.py 摇篮 5 4 4         单出一张空框：宽 深 高，圆的东西最后加一个「圆」
# 要装 pillow
import glob, math, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
ITEMS={'书架':(6,3,10,0),'五斗柜':(6,3,4,0),'沙发':(10,5,5,0),'小圆床':(9,9,5,1),'浴缸':(10,6,4,0),'洗手台':(5,4,5,0),'边柜':(5,3,4,0),'餐桌':(8,8,4,1),'椅子':(5,5,6,0),'衣帽架':(3,3,9,1),'台灯':(2,2,4,1),'玩具篮':(3,3,3,1),'盆栽':(2,2,3,1),'兔兔':(2,2,3,0),'星星抱枕':(2,1,2,0),'拖鞋':(3,2,1,0),'圆地毯':(12,12,0,1)}
LINE=.057   # 描边多粗：一格的几成。12/24 量的：屋里顺眼的家具都在这上下，兔兔懒人沙发粗了一倍多，一眼不是一家的
DEG=30   # 俯角，要跟娃屋 shell.js 的 PITCH 一样
A=4; N=1024*A; K=math.sin(math.radians(DEG)); INK='#8f6148'
def proj(S,CX,CY):
    V=S*math.sqrt(2)*math.cos(math.radians(DEG)); return lambda x,y,z:(CX+S*(x-z),CY+S*K*(x+z)-V*y)
def ln(d,a,b,c,w): d.line([a,b],fill=c,width=int(w*A))
def ring(d,P,cx,cz,r,y,c=INK,w=3,rz=None): d.line([P(cx+r*math.cos(t/90*math.pi),y,cz+(rz or r)*math.sin(t/90*math.pi)) for t in range(181)],fill=c,width=int(w*A),joint='curve')
# 手机竖屏那一块：9:16，左右正好 25 格，墙角在正中、从上往下 47.5%。娃屋 shell.js 的镜头也是照这个钉死的
PW,PH=1152,2048; PS=PW/25*A; PHONE=lambda: proj(PS,PW*A/2,PH*A*.475)
def hero(im,x,z):   # 小主角：从娃屋里抠出来的真样子、真个头，脚踩在 (x,z)
    h=Image.open('主角.png').convert('RGBA'); u,v=proj(PW/25,PW/2,PH*.475)(x,0,z); im.paste(h,(round(u-176),round(v-379)),h); return im
def ruler():
    W,H=PW*A,PH*A; P=PHONE(); F=70; im=Image.new('RGB',(W,H),'#f1d6a8'); d=ImageDraw.Draw(im)
    d.polygon([P(0,0,0),P(0,0,F),P(0,F,F),P(0,F,0)],fill='#efe9f6'); d.polygon([P(0,0,0),P(F,0,0),P(F,F,0),P(0,F,0)],fill='#efe9f6')
    for big in (0,1):
        for t in range(F+1):
            if (t%5==0)!=bool(big): continue
            w=2 if big else 1; f='#cfa973' if big else '#e0bf8c'; q='#c3b6da' if big else '#dcd3ea'
            ln(d,P(t,0,0),P(t,0,F),f,w); ln(d,P(0,0,t),P(F,0,t),f,w)
            for a,b in [((t,0,0),(t,F,0)),((0,0,t),(0,F,t)),((0,t,0),(F,t,0)),((0,t,0),(0,t,F))]: ln(d,P(*a),P(*b),q,w)
    for b in [(0,F,0),(F,0,0),(0,0,F)]: ln(d,P(0,0,0),P(*b),INK,3)
    box(d,P,4,4,4,0,11,3); ring(d,P,13,20,3,0)
    hero(im.resize((PW,PH),Image.LANCZOS),11.4,11.4).save('angle_ref.png')
def box(d,P,w,dp,h,rnd,x0=0,z0=0,edge=3):
    x1,z1=x0+w,z0+dp
    top=[P(x0,h,z0),P(x1,h,z0),P(x1,h,z1),P(x0,h,z1)]; d.polygon(top,fill='#fff4e4')
    if h: d.polygon([P(x0,0,z1),P(x1,0,z1),P(x1,h,z1),P(x0,h,z1)],fill='#f6cfd3'); d.polygon([P(x1,0,z0),P(x1,0,z1),P(x1,h,z1),P(x1,h,z0)],fill='#eef0f4')
    g='#d3b7ac'
    for i in range(w+1): ln(d,P(x0+i,h,z0),P(x0+i,h,z1),g,1.2); h and ln(d,P(x0+i,0,z1),P(x0+i,h,z1),g,1.2)
    for i in range(dp+1): ln(d,P(x0,h,z0+i),P(x1,h,z0+i),g,1.2); h and ln(d,P(x1,0,z0+i),P(x1,h,z0+i),g,1.2)
    for y in range(h): ln(d,P(x0,y,z1),P(x1,y,z1),g,1.2); ln(d,P(x1,y,z0),P(x1,y,z1),g,1.2)
    e=[top+[top[0]]]
    if h: e+=[[P(x0,h,z1),P(x0,0,z1),P(x1,0,z1),P(x1,h,z1)],[P(x1,0,z1),P(x1,0,z0),P(x1,h,z0)]]
    for l in e: d.line(l,fill=INK,width=round(edge*A),joint='curve')
    if rnd: ring(d,P,x0+w/2,z0+dp/2,w/2,h,'#3f8fd0',edge,dp/2)
def room():   # 画风参考图的白模：一间摆好家具的餐厅，角度跟娃屋一样。9:16 竖图
    W,H=PW*A,PH*A; P=PHONE(); F=40; im=Image.new('RGB',(W,H),'#f1d6a8'); d=ImageDraw.Draw(im)
    d.polygon([P(0,0,0),P(0,0,F),P(0,F,F),P(0,F,0)],fill='#efe9f6'); d.polygon([P(0,0,0),P(F,0,0),P(F,F,0),P(0,F,0)],fill='#efe9f6')
    for t in range(0,F+1,2): ln(d,P(t,0,0),P(t,0,F),'#dfbd88',1.5); ln(d,P(0,0,t),P(F,0,t),'#dfbd88',1.5)
    for b in [(0,F,0),(F,0,0),(0,0,F)]: ln(d,P(0,0,0),P(*b),INK,3)
    for q in [[P(5.5,5,0),P(11,5,0),P(11,11,0),P(5.5,11,0)]]: d.polygon(q,fill='#cfe6f2'); d.line(q+[q[0]],fill=INK,width=3*A)   # 窗
    ring(d,P,13,13,8.5,0)                                                   # 圆地毯
    box(d,P,3,6,10,0,0,4); box(d,P,5,3,4,0,6,0)                              # 书架（靠左墙）、边柜（靠右墙）
    def cyl(cx,cz,rr,y0,y1,c='#fff4e4'):
        a=[(cx+rr*math.cos(t/90*math.pi),cz+rr*math.sin(t/90*math.pi)) for t in range(181)]
        for i in range(int((y1-y0)*24)+1): d.polygon([P(x,y0+i/24,z) for x,z in a],fill='#f6cfd3')
        d.polygon([P(x,y1,z) for x,z in a],fill=c); ring(d,P,cx,cz,rr,y1); d.line([P(x,y0,z) for x,z in [(cx+rr*math.cos(t/90*math.pi),cz+rr*math.sin(t/90*math.pi)) for t in range(-22,69)]],fill=INK,width=3*A,joint='curve')
        L,R=P(cx-rr/math.sqrt(2),y0,cz+rr/math.sqrt(2)),P(cx+rr/math.sqrt(2),y0,cz-rr/math.sqrt(2)); h=P(0,y1,0)[1]-P(0,y0,0)[1]
        for q in (L,R): ln(d,q,(q[0],q[1]+h),INK,3)
    def chair(x,z,back):
        if back=='x': box(d,P,1,5,6,0,x,z); box(d,P,4,5,2,0,x+1,z)
        else: box(d,P,5,1,6,0,x,z); box(d,P,5,4,2,0,x,z+1)
    chair(10.5,4,'z'); chair(4,10.5,'x'); cyl(13,13,.9,0,3.4); cyl(13,13,4,3.4,4); cyl(23.5,14,1,0,3); cyl(14.2,23.2,1.5,0,3)
    hero(im.resize((PW,PH),Image.LANCZOS),19,19).save('画风图白模_餐厅.png')
def scale(w,dp,h): return 760/max(w+dp,K*(w+dp)+math.sqrt(2)*math.cos(math.radians(DEG))*h)   # 1024 的图里一格多少像素
def edge(w,dp,h): return max(2,round(scale(w,dp,h)*LINE*2)/2)
def say(n,w,dp,h,rnd): return f'画：{n}，宽{w}格 深{dp}格 高{h}格，描边 {edge(w,dp,h):g} 像素'
def frame(n,w,dp,h,rnd):
    vs=math.sqrt(2)*math.cos(math.radians(DEG)); S=scale(w,dp,h)*A; P=proj(S,N/2-S*(w-dp)/2,N/2-(S*K*(w+dp)-S*vs*h)/2)
    im=Image.new('RGBA',(N,N),(0,0,0,0)); box(ImageDraw.Draw(im),P,w,dp,h,rnd,edge=edge(w,dp,h)); f=f'boxes/{n}_宽{w}深{dp}高{h}.png'; im.resize((1024,1024),Image.LANCZOS).save(f); return f
os.makedirs('boxes',exist_ok=True)
if len(sys.argv)>=5: v=(*map(int,sys.argv[2:5]),len(sys.argv)>5); print(frame(sys.argv[1],*v)); print(say(sys.argv[1],*v))
else:
    ruler(); room(); [(frame(n,*v),print(say(n,*v))) for n,v in ITEMS.items()]
    for f in glob.glob('styles/*.md'):
        n=os.path.basename(f)[:-3]
        if n!='自己写一张': open(f'贴这份_{n}.md','w').write(open('rules.md').read().rstrip()+'\n\n---\n\n'+open(f).read())
