# Live Order Dashboard · 现场采购预约实时大屏

用一台电脑和几部手机演示现场预约。参与者在手机上选择名称、填写数量，投影端同步显示累计量和最近的提交。适合在可信局域网里做活动演练、课堂演示，或学习 Flask 和 Socket.IO 的事件推送。

**先了解数据边界**　服务只在一个 Python 进程中保存累计值，重启即清零。任何能打开录入页的人都能查看名单、选择任意名称并重复提交。演示时请用代号，避免填写真实姓名、联系方式或敏感业务数据。

## 快速开始

准备 Git 和 Python，推荐 Python 3.13。大屏浏览器需要能访问 BootCDN 加载 Socket.IO 4.7.2。无需 Node.js 或数据库。

```bash
git clone https://github.com/muyang478/live-order-dashboard.git
cd live-order-dashboard
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

保持终端运行。按 Ctrl+C 可停止服务。

## 两个标签页跑通一轮

1. 打开 [大屏](http://127.0.0.1:5000/screen)，点击遮罩启用声音。确认左上角显示「服务器已连接」。
2. 打开 [录入页](http://127.0.0.1:5000/input)，选「演示一组」，输入 12 并提交。大屏应显示 012，右侧出现一条记录，倒计时从 05:00 开始。
3. 选择「演示二组」提交 8.5。累计值为 20.5 万斤，三位滚轮四舍五入显示 021，右侧保留单笔小数。超过五条后，列表每两秒轮换一次。
4. 最后 20 秒滚轮开始转动，归零后依次停在实际累计量上。倒计时只控制动画，归零后仍可提交，计时不会自动重开。
5. 如已设置管理口令，打开 [控制页](http://127.0.0.1:5000/admin_control) 输入口令并确认。累计量和在线大屏的列表、倒计时都会复位。清零无法撤销。

## 多台设备接入

让电脑和手机连接同一可信网络。停止服务，在启动终端设置下列变量，然后重新运行启动命令。只需本机演示时可跳过这一步。

| 环境变量 | 默认值 | 用途 |
| --- | --- | --- |
| HOST | 127.0.0.1 | 设成电脑的局域网 IPv4 地址可供同网设备访问 |
| PORT | 5000 | 端口被占用时可换成 5001，并同步修改访问链接 |
| ADMIN_PASSWORD | 未设置 | 未设置或全空白时拒绝重置。建议使用一次性随机口令 |

PowerShell 示例，使用 PowerShell 7 的隐藏输入功能。

```powershell
$env:HOST = Read-Host "电脑的局域网 IPv4 地址"
$env:ADMIN_PASSWORD = Read-Host "本次重置口令" -MaskInput
.\.venv\Scripts\python.exe app.py
```

Bash 示例

```bash
read -rp "电脑的局域网 IPv4 地址 " HOST
read -rsp "本次重置口令 " ADMIN_PASSWORD
export HOST ADMIN_PASSWORD
python app.py
```

Windows 可用 `ipconfig` 查看当前网络适配器的 IPv4 地址。例如电脑地址为 `192.168.1.20` 时，手机打开 `http://192.168.1.20:5000/input`，投影电脑打开同一地址的 `/screen`。也可以自己把录入链接制作成二维码。指定局域网地址后，本机浏览器也使用该地址。

**避免直接暴露到公网。** 内置开发服务器使用 HTTP，口令和预约信息会以明文传输。正式使用前请配置 HTTPS、访问控制、身份验证、请求限流、持久化与备份。当前实现依赖单进程内存和线程锁，多进程部署会导致各进程的累计值不一致。

## 换成自己的演示名单

将根目录的 `dealers.example.txt` 复制为 `dealers.txt`，以 UTF-8 保存，每行一个代号。空行会被跳过。

```text
北区一队
南区二队
体验组
```

刷新手机录入页即可看到改动。服务端在提交时重新检查名单。缺少本地文件时自动使用示例，空文件则没有可选项。真实名单应留在本机，提交前可用 `git check-ignore dealers.txt` 确认忽略规则。程序直接读取进程环境变量，不会自动加载 .env 文件。

## 工作原理

```mermaid
sequenceDiagram
    participant M as 手机
    participant S as Flask 服务
    participant D as 大屏
    D->>S: 连接 Socket.IO
    S-->>D: snapshot 当前总量
    M->>S: POST /submit_sales
    S->>S: 校验名单和数量，加锁累计
    S-->>D: update_data 总量、名称、单笔数量
    S-->>M: JSON 提交结果
```

| 路径或事件 | 说明 |
| --- | --- |
| GET / | 检查 HTTP 服务是否启动 |
| GET /input、/screen、/admin_control | 分别渲染 templates 下的 mobile、screen、admin 页面 |
| POST /submit_sales | JSON 示例 `{"name":"演示一组","amount":"12.50"}`。单位为万斤，最小 0.01，最多两位小数，累计不得超过 999 |
| POST /api_reset | JSON 字段 password。禁用或校验失败返回 403，成功广播 reset_screen |
| snapshot | 新连接和重连时发送当前 total |
| update_data | 广播 total、dealer、latest。已连接的客户端均可收到名称和数量 |
| reset_screen | 通知在线大屏清空本轮状态 |

接口返回 JSON 字段 status 和 msg。成功返回 HTTP 200，名称或数量不合法返回 400。后端在 `app.py` 中用 Decimal 累计，三位数限制与大屏滚轮配套。若修改单位或位数，请同时调整服务端校验、手机输入框、滚轮位数及测试。

## 测试和排查

在已安装依赖的环境运行 `python -m unittest -v`。Windows 未激活虚拟环境时使用 `.\.venv\Scripts\python.exe -m unittest -v`。测试通过 Flask HTTP 客户端和 Socket.IO 测试客户端验证页面、广播、重连、数值边界和重置权限。

| 现象 | 检查方法 |
| --- | --- |
| 手机打不开 | 核对 HOST、端口、防火墙的专用网络规则和 Wi-Fi 客户端隔离设置。手机上的 127.0.0.1 指向手机自身 |
| 大屏一直等待连接 | 检查浏览器网络面板中 Socket.IO 脚本和 /socket.io/ 轮询请求。离线演示前可将客户端库放入本机 static 目录，并修改 screen.html 的脚本地址 |
| 刷新后列表消失 | 列表和倒计时只存在各自浏览器里。重连只同步总量，离线期间的提交或复位事件不会补发。建议先开好所有大屏，再开始录入 |
| 两块屏幕时间不同 | 每块屏幕从自己收到的第一笔提交开始计时，后台标签页也可能被浏览器降频 |
| 没有声音 | 点击大屏遮罩，确认浏览器允许播放音频。提示音由 Web Audio 合成 |

## 许可证

项目代码采用 [MIT 许可证](LICENSE)。示例名单为虚构数据。自行替换的素材和第三方库请遵守各自的授权条款。
