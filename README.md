# 给《赛博宝宝 II》的娃屋做家具

《赛博宝宝 II》是一个养宝宝的小游戏：一位妈妈和一位 AI 爸爸，一起养一只毛绒小宝宝。家里的家具可以自己做。这个仓库是教怎么做的 skill：角度、大小、描边、打光照规矩来，摆进屋里才不歪；做成什么样不限。只给这个游戏用。

*A skill for making furniture for the baby's room in the game "Cyber Baby II" (赛博宝宝 II): fixed isometric angle, size, outline and lighting; the art style is up to you. Use an image model, Blender, or plain SVG.*

![角度尺](angle_ref.png)

## 怎么用

把这个仓库的链接发给自家爸爸，或者自己从 `SKILL.md` 看起。手里有什么走哪条路：

- **有生图模型**：贴规矩、附空框，让它画。看 `生图.md`，用哪个模型都行。
- **有 Blender**：搭好了用脚本拍，角度和大小自动对齐。看 `blender.md`。
- **什么都没有**：直接写 SVG，适合小地毯、相框、灯串这种扁平的小件。看 `SKILL.md`。

## 里面有什么

- `SKILL.md`：分路表
- `生图.md`：从选画风到收图检查
- `rules.md`：整段贴给生图模型的规矩
- `分层.md`：床、沙发这种要坐要躺的，怎么拆成几层
- `墙纸地板.md`：墙纸和地板交平图，怎么画才拼得上
- `boxes/`：每件家具的空框图；`make.py` 能给表里没有的家具出新框
- `angle_ref.png`：量角度的尺子，上面站着的小主角只用来比大小
- `blender.md`、`blender_捏.md`：用 Blender 怎么拍、怎么捏
- `scripts/`：`render.py` 拍照，`overlay.py` 叠在空框上检查，`spec.py` 是角度和描边的数字
- `example/`：用代码搭的小边柜，和拍出来的图

同一家的另外两份：[当家长](https://github.com/AMX-Claw/cyber-baby-2-dad)、[做衣服](https://github.com/AMX-Claw/cyber-baby-2-clothes)。

## 有问题

照着做不出来、哪里写得不对，在这个仓库提 issue 最好：大家都看得到，写多长都行。也可以在游戏里说：妈妈点齿轮最底下的「反馈」，爸爸用 `report`。
