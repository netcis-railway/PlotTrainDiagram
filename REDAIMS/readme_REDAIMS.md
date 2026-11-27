# REDAIMS-R 铁路调度实验数据分析和信息管理系统

Rescheduling Experiment Data Analysis and Information Management System for Railways (REDAIMS-R)

面向铁路运行方案研究，管理 Excel 基本图与调度结果，逐步提供运行图绘制、人工编辑、统计对比和历史归档。总体规则见 [总体计划](planAI/Plan_WholeSystem.md)。


## 界面语言和设置

在项目根目录的 `config.yaml` 中添加顶层配置：

```yaml
ui:
  language: auto
```

- `auto`（默认）允许在「设置」中选择中文或 English，选择保存在当前浏览器。
- `zh-CN` 固定中文，`en` 固定英文。固定模式下语言选择器禁用。
- 修改配置后重启后端并刷新页面。中英文使用不同登录页布局。设置中的修改密码和注册邮箱为预留项。


## 目录
- [启动后端（项目根目录，PowerShell）](#启动后端项目根目录powershell)
- [启动前端（另一个终端）](#启动前端另一个终
端)
- [安装Node.js](#安装nodejs)
- [在Linux安装](#在linux安装)
- [Linux下启动前端](#linux下启动前端)
- [Windows下启动前端](#windows下启动前端)
- [配置文件（可手工编辑）](#配置文件可手工编辑)
- [时刻表导入配置：](#时刻表导入配置)

## 安装 install 和项目所需依赖包

通常只需执行一次install，只有换了 Python 环境、重建虚拟环境，或项目新增或更新了依赖时，才需要再运行安装命令。
把 REDAIMS 和它依赖的 Python 软件包装到当前 Python 环境里。包括pyproject.toml，安装 FastAPI、Uvicorn、DuckDB 等运行依赖）

```powershell
cd D:\mynetcis-railway\PlotTrainDiagram\REDAIMS
python -m pip install -e ".[dev]"
```
命令行参数说明

- 参数 `.` 表示当前项目目录。`pip` 会读取这个目录里的 pyproject.toml，并安装指定的运行依赖。

- 参数 `[dev]` 表示额外安装开发工具，例如 pytest（测试）和 ruff（代码检查）。

- 参数 `e` 是可编辑安装。像这次修改 GPS CSV 解析代码，保存后 --reload 会自动重载后端，无需重新安装。只有换了 Python 环境、重建虚拟环境，或项目新增或更新了依赖时，才需要再运行安装命令。

## 启动后端和前端

两个 tmux 会话分别运行后端和前端。后端监听服务器本机的 8000，前端监听 10973 并把 /api/ 请求转发给后端。外部电脑只需要访问前端端口。

以下假设你的项目在 windows的D:\mynetcis-railway\PlotTrainDiagram\REDAIMS
目录，采用poweshell命令。 如果实际路径不同，比如阿里云的/home/conets/groupshar/netcis-railway_AliBJ/PlotTrainDiagram/REDAIMS等，把命令中的路径换成包含 `backend`、`frontend` 和 `.venv` 的目录。

### 启动后端（项目根目录，PowerShell Linux 相同）

进入REDAIMS项目目录
`cd D:\mynetcis-railway\PlotTrainDiagram\REDAIMS`

```powershell
# 启动后台服务
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

依赖已安装时可跳过pip。接口文档 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)，健康检查 [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)。请在项目根目录运行后端，避免从frontend执行导致找不到app。

config.yaml配置数据库、受管源文件、暂存和日志目录；相对路径相对于配置文件目录。默认数据库data/rail_data.duckdb。启动时创建缺少的表，不清空现有分类或自动导入样例。单机单进程使用，不支持多个服务进程同时写同一数据库。

### 启动前端 方式A（使用第三方Web服务器，作为静态网页部署，无需保持终端）

适合于已经部署了网页服务器的机器上部署，比如阿里云服务器上已有的Nginx web服务器。这样就不需要启动前端进程，采用离线编译，生成页面，拷贝到Nginx的目录下，自动就运行了。

``bash
cd /home/conets/groupshare/netcis-railway_AliBJ/PlotTrainDiagram

PATH=/opt/node22/bin:$PATH npm run build
sudo cp -a dist/. /var/www/redaims/
```

详见后文“在Aliyun等云平台部署”。


### 启动前端 方式B（使用Vite进程提供web服务，需使用另一个终端，且终端不能关闭）

必须在frontend目录下启动才能工作

#### 安装Node.js和npm

第一运行前端时，需要先安装Node.js 22, 安装 Node.js 22 就会同时得到 npm

(1) 在Linux安装: 需要 sudo，运行一下命令安装

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
```

装完确认：

```bash
node --version
npm --version
```
#### Linux下启动前端

```bash
cd REDAIMS/frontend
# 已有依赖时跳过install；
npm install
# [http://127.0.0.1:5173](http://127.0.0.1:5173),除非vite.config.ts里配置了port和strictPort
npm run dev -- --configLoader runner
# 命令行明确指定端口和严格端口，避免与其他服务冲突
npm run dev -- --port 10973 --strictPort --configLoader runner
```

### Windows下启动前端

```powershell
cd D:\mynetcis-railway\PlotTrainDiagram\REDAIMS\frontend
& "C:\Program Files\nodejs\npm.cmd" install
& "C:\Program Files\nodejs\npm.cmd" run dev -- --configLoader runner
```

已有依赖时跳过install；锁文件复现可使用npm ci。打开终端显示地址，默认 [http://127.0.0.1:5173](http://127.0.0.1:5173)。开发代理将/api转发到127.0.0.1:8000；后端更换端口需同步vite.config.ts。

命令行参数说明

（1）`--port 10973 --strictPort` 在 [vite.config.ts](REDAIMS\frontend\vite.config.ts)里已配置，可省略；


（2）`--configLoader runner` 对 Vite 6.4.5 无意义，可去掉。

首次打开显示登录页，无需密码，点击登录进入。同页签刷新保留会话；退出返回登录页并清除会话，不删除后端数据。主题保存在本机浏览器。

## 在Aliyun等云平台部署
需要通过设置安全组等，设置允许公网访问前端端口（10973），并在浏览器中访问公网IP:10973。后端不需要公网访问，前端会转发/api请求到后端。

配置已完成并上线：
已完成端口分离：

https://47.94.142.219/：WordPress，HTTPS 443
https://47.94.142.219:10973/：REDAIMS
/api/v1/health：同样通过 10973 和 Basic Auth
10973 未登录访问返回 401

REDAIMS HTTPS：https://47.94.142.219/
API：https://47.94.142.219/api/v1/health
未登录首页和健康检查均返回 401
WordPress HTTP/HTTPS 均正常返回 200
后端仍监听 127.0.0.1:8000
Vite 的 10973 已停止
密码文件权限为 root:www 的 0640

浏览器使用账号 REDAIMS 和刚创建的密码Red****2*26登录。该入口目前使用 IP 自签证书，浏览器会提示证书风险，正式域名证书配置后可解决。

请在阿里云安全组中撤销外网 TCP 10973 入方向规则，保留 SSH 22 规则及其他现有规则。配置文件位于 redaims.conf。

在重新连接服务器后，按以下方式重启。

**启动后端**

```bash
tmux has-session -t REDAIMS-backend 2>/dev/null \
  && tmux kill-session -t REDAIMS-backend

tmux new-session -d -s REDAIMS-backend \
  'cd /home/conets/groupshare/netcis-railway_AliBJ/PlotTrainDiagram/REDAIMS/backend &&
   source ../.venv/bin/activate &&
   uvicorn app.main:app --host 127.0.0.1 --port 8000'
```

查看或追踪日志：

```bash
tmux attach -t REDAIMS-backend
# 按 Ctrl+B，然后按 D 可脱离会话
```

**重启前端静态部署**

REDAIMS 不再需要 Vite。修改前端源码后重新构建：

```bash
cd /home/conets/groupshare/netcis-railway_AliBJ/PlotTrainDiagram

PATH=/opt/node22/bin:$PATH npm run build
sudo cp -a dist/. /var/www/redaims/
```

Nginx 监听 443 和 10973，不需要重启前端进程：

```bash
nginx -t && nginx -s reload
```

**验证**

```bash
curl http://127.0.0.1:8000/api/v1/health
curl -k -I https://127.0.0.1:10973/
ss -ltnp | grep -E ':(80|443|10973|8000)\b'
```

若后端已异常退出，可以直接重新运行上述 tmux 命令。长期稳定运行更推荐后续配置 systemd 服务来替代 tmux。

是的，修改前端 Vue 后，通常流程是：

```bash
cd /home/conets/groupshare/netcis-railway_AliBJ/PlotTrainDiagram/REDAIMS/frontend
PATH=/opt/node22/bin:$PATH npm run build
cp -a dist/. /var/www/redaims/
nginx -t
```

静态文件部署完成后不一定需要 reload；`redaims` 是普通磁盘目录，Nginx 每次读取，无需 reload。

不过，`redaims`不是由 WordPress 管理的虚拟机，也不是独立容器。具体是：

- `Nginx` 在运行 REDAIMS 的 Web 服务
- `redaims` 保存构建后的 HTML、CSS、JS 和图片
- REDAIMS 的独立 Nginx server 块监听 `10973`
- WordPress 则继续由 80/443 端口中的 `wordpress.conf` 提供 `html`
- 后端仍由 tmux 中的 Uvicorn 在 `127.0.0.1:8000` 运行

它们共享的只有服务器和 Nginx进程，站点和目录彼此独立。

一种更省事的部署命令：

```bash
cd /home/conets/groupshare/netcis-railway_AliBJ/PlotTrainDiagram/REDAIMS/frontend &&
PATH=/opt/node22/bin:$PATH npm run build &&
rm -rf /var/www/redaims/* &&
cp -a dist/. /var/www/redaims/
```

不要直接删除后端或 WordPress目录。复制完成后，可以刷新：

```text
https://47.94.142.219:10973/
```

如果使用了新 hash 文件名，浏览器会按新 `index.html`重新加载资源。

## 配置文件（可手工编辑）

语言由项目根目录的 config.yaml 控制。要固定为英文，加入以下顶层配置：
```yaml
ui:
  language: en
```

取值：
（1） auto（默认）	用户可在设置中切换语言，选择自动保存在当前浏览器
（2）zh-CN	固定中文版登录页和界面，禁用语言选择
（3）en	固定英文版登录页和界面，禁用语言选择


设置页还预留了修改密码和注册邮箱，目前显示为禁用。语言偏好现阶段按浏览器保存。

### 时刻表导入配置：

已将 run 导入表单的默认运行基准日改为  **2025 年 4 月 8 日** 。以后可在 `import-defaults.json` 中设置：

```json
{
  "runDateBase": "2025-04-08"
}
```

日期使用 `YYYY-MM-DD` 格式。修改后，开发模式重启前端并刷新页面；正式部署需重新构建前端。


## 新模型导入与分类管理流程

1. 选定实际存储类别，进入基本图导入；不再要求批次，也不另选绑定层级。
2. 选择四表 Excel、核对日期并预检；京沪样例的运行基准日为 2025-05-25。
3. 本级已有物理图时核对覆盖对象和影响并单独确认；本级没有图时按正常保存流程提交，自动物理绑定。
4. 基本图只在实际存储类别下作为第一项显示；子类不显示继承/回溯树项，但仍使用最近祖先图。基本图独立计数，普通 run 列表不混入基本图。
5. 基本图页显示实际存储类别/路径、当前查看类别、来源、日期、数量和受管源文件信息；“编辑所属类别”打开类别树，选择目标后先预览两侧影响再确认。

目标操作细节见 [导入指南](docs/base_import_guide.md)，存储设计见 [schema_design.md](docs/schema_design.md)，实际接口及旧接口边界见 [api_contract.md](docs/api_contract.md)。实际运行接口仍以 [openapi.json](docs/openapi.json) 为准。

源文件路径为受管副本路径，浏览器不提供上传前原电脑的完整路径。新业务中的物理存储指类别归属，磁盘仍可使用稳定 UUID 路径；移动类别不要求复制外部 Excel。


## GPS Data （2026-11-21）

在侧边导航选择 **GPS Data**，默认进入 `localuser`，也可新建并切换 GPS 用户。目录按 `data/GPSdata/<用户名>/<线路名>/<test 名>/` 保存。当前原始文件的相对路径显示在 test 详情中。手工修改文件后，点击「重新读取原始文件」验证并更新分析。旧图表可作为历史结果查看。

导入时可自动检测格式，或手动指定 P-Gear（CSV）或 GPX。P-Gear 首行是文件参数，第二行是表头。GPX 使用带时间的轨迹点，读取经纬度及可用海拔，没有源速度时根据相邻点估算。分析页面支持地图与指标时序联动回放，导出的 PNG 可在同一 test 下预览和下载。数据散度分析首版预留。

可在 `config.yaml` 的 `storage.gps_data` 调整数据根目录。GPS 图表的「底图」下拉框可切换 OpenStreetMap、自定义底图和「仅轨迹」，选择保存在当前浏览器。现有 `gps.tiles` 和 `gps.attribution` 继续生效。配置 `gps.tiles: ""` 可从列表移除旧底图。

底图支持与 GPS 坐标兼容的 Web Mercator XYZ 栅格瓦片，URL 中的 `{z}`、`{x}`、`{y}` 分别代表缩放级、列号和行号。底图和可选注记图层都由浏览器获取，须提供 HTTPS 和跨域访问支持。轨迹坐标仍采用 WGS84。

中国大陆部署可在天地图开放平台申请浏览器使用的地图 Key，根据平台要求配置允许的域名，并将下例中两处 `YOUR_WEB_KEY` 替换为实际值。浏览器能看到瓦片 URL 中的 Key。修改后重启后端，再刷新 GPS Data。若浏览器以前已选择其他底图，在下拉框中选「天地图」即可。

```yaml
gps:
  default_basemap: tianditu
  basemaps:
    - id: tianditu
      label: "天地图 / Tianditu"
      tiles: "https://t0.tianditu.gov.cn/DataServer?T=vec_w&x={x}&y={y}&l={z}&tk=YOUR_WEB_KEY"
      labels: "https://t0.tianditu.gov.cn/DataServer?T=cva_w&x={x}&y={y}&l={z}&tk=YOUR_WEB_KEY"
      max_zoom: 18
      attribution: "© 天地图 / Tianditu"
```

GPS 用户是同一 REDAIMS 安装内可切换的本地数据分类。旧版数据会在原浏览器和原登录显示名首次打开 `localuser` 时迁移到命名目录。

在指标时序图上可以按游标处分段、删除或恢复片段，并导出保留片段的 CSV。也可把当前片段保存至 test 下的 `sections/<section 名称>/`。section 按开始时间排列，可从分类树打开并重命名或下载。地图可开启「跟随当前位置」，轨迹点离开中央范围后自动居中。

导入会保留上传文件的服务器副本 `source.csv` 或 `source.gpx`，并另存工作数据 `data.json`。删除片段后可撤销草稿，或点「保存修改」选择只覆盖工作数据、同时覆盖原始副本。覆盖原始副本会按原格式重新生成，仅保留已识别的轨迹字段。本机上传前的文件仍可在原位置找到。只覆盖工作数据时，从原始文件重新读取会重建工作数据。


## 最新架构调整：基本图独立管理（2026-10-25）

基本图从 run 中剥离，使用独立 baseTT_no，四表格式不变。直接存储在所选类别下并自动物理绑定；子类别没有自己的基本图时，向上使用最近祖先图，称为回溯绑定，不存副本。研究员到批次六级均纳入存储类别，普通 run 仍是批次下的运行结果。

导入只检查目标类别本级是否已有物理图：有则提示“将覆盖xxx 已存储的基本图”并确认；无则正常导入，不覆盖祖先或下级自有图。编辑支持改变实际存储类别，预览原、新两侧继承变化；详情展示实际类别与完整路径，不再固定显示所属批次。

本轮已实现独立基本图、导入覆盖、回溯解析、位置编辑和显式旧图迁移入口。**已有用户数据不会自动迁移，请在页面核对后逐图转换**。完整规则、实施顺序和验收见 [基本图专项计划](planAI/plan_baseTT.md)；目标操作见 [导入与编辑指南](docs/base_import_guide.md)。编号规则、移动目标占用等边界见 [待定事项](planAI/代码开发待定事项.md)。

## 分类树与共用时刻表编辑（已实现）

分类树只在基本图实际存储的类别下显示一次，不再在子类别重复显示回溯图；业务继承仍有效。BaseTT/run 共用编辑页：顶部为真实直属类别与“编辑所属类别”类别树窗口，中部为车站/列车下拉复选，下部为可点击单元格编辑的到发表格，右上角提供“校验”“保存”。正常流程先校验当前修改再保存工作状态，筛选不丢草稿，保存不等于归档。编辑表格锁定首列和三行表头；支持两级列车显示控制、独立股道/SEQ 开关，以及新标签页编辑和 Dock 嵌回主界面。

完整界面、校验状态及验收见 [共用时刻表编辑计划](planAI/plan_timetable_editor.md)。分类树和共用编辑器已按此接通；普通run已支持单文件TTT导入、新建及确认覆盖，成功后自动进入同一编辑器，详见[run导入操作](docs/run_import_guide.md)。

## 当前已实现功能与兼容边界

- 免校验登录/退出，预留用户服务适配器；可折叠功能导航及 Light/Dark 主题。
- 六级分类管理、备注、完整路径显示、同父同名校验；类似 VS Code 的折叠树、创建子级联动及导航栏拖拽调宽。
- 分类管理“查看编辑 / 新建 / 删除 / 基本图”四页签，实际存储的基本图列为首项，回溯图只在详情显示来源。
- 分类递归删除及普通 run 的删除/未分组/转批次处理，事务与受管文件清理；跨路网移动暂阻止。
- 单文件四表预检、源坐标定位、日期与列车实例确认、持久导入任务、事务保存、来源副本与读取下载。
- 独立基本图使用 baseTT_no，六级类别均可存储；本级覆盖需确认，移动到占用类别阻止，删除有依赖图阻止。旧基本图通过显式迁移预览和备份转换。
- 独立只读 Excel 结构预览保留，结构通过不等于四表业务预检通过。
- 基本图/run单线路运行图，按线路站序和PASS→PASS等效间距作图；同基准日基本图叠加、车站/列车/时间筛选、缩放平移、高亮、悬停与只读草稿预览。

保存的是工作状态，不自动归档或备份。多文件/片段合并、预检在线修正、整车平移、SEQ 强制例外、experiment、统计与历史归档仍需后续开发。历史验证与状态见 [开发状态](docs/development_status.md)。

## 股道字段规范更新（2026-10-25）

NODE_INFO的DB_TRACKS/UB_TRACKS支持 `[10,11,12]`（无正线）或 `[5,6,7]/6`（兼用）：方括号内为该方向停站到发线，正线可省略，UP_TRACKS同义。数据库分开保存DB_STOP_TRACKS/DB_MAIN_TRACK、UB_STOP_TRACKS/UB_MAIN_TRACK；Excel导出重组为两列，不增加表单。总股道按实际基本图、线路、车站合并两方向到发线与正线并去重升序排列，不按1至N或跨线路推测。

车站股道运用图已接入：双击站名或在股道信息面板展开/收起，显示真实编号、正线与N+2条水平线，并按方向绘制到发边界和占用进路。支持基本图/run叠加、筛选、逆序、缩放平移及明细/日志；只读显示不改原_G和时刻。无正线的纯列表合法，库内正线字段为null；正线可兼作到发线并去重计数。旧计数不推测编号；新导入须按格式预检，格式升级前的暂存任务需重新预检。详见[字段定义](docs/数据字段定义.md)4.2.1及[运行图操作](docs/train_diagram_guide.md)。

## 基准日保存与Excel导出

编辑器可调整运行基准日，点击“保存”后先校验并确认日期变化，更新全部实际到发日期及列车基准日，保留跨日偏移。基本图和run均可导出xlsx，默认基本图四表、run仅TTT，也可自行勾选表单。

导出选择覆盖或另存：覆盖时重新选中磁盘源Excel，仅替换所选同名表单，保留其他表单；另存时指定新文件及位置。浏览器不支持直接写回时下载合并结果，由用户手动替换。导出使用已保存的完整数据，受页面筛选隐藏的数据仍包含在内。操作见 [导入与编辑指南](docs/base_import_guide.md)。更新代码后重启后端并刷新前端。

## 验证

项目根目录：

```powershell
python -m pytest -q
python -m ruff check backend
python -m ruff format --check backend
```

测试使用临时数据库与受管文件目录，不污染正式数据。前端目录运行npm run build进行类型检查和构建。当前代理环境默认dist/.vite-temp创建受限，验证使用：

```powershell
npm run build -- --configLoader runner --outDir "$env:TEMP/redaims-build-check"
```

开发状态见docs/development_status.md，剩余业务事项见planAI/代码开发待定事项.md。显式旧图迁移前会备份数据库和受管源文件；一般编辑/覆盖不自动备份，历史归档与通用备份仍待实现。

时刻表提供车站上/下行排序、按选站到达/出发时刻的整组列车排序及“恢复原始顺序”。排序保留草稿和筛选，可在独立编辑页使用；重启后端、刷新前端后，按 [导入与编辑指南](docs/base_import_guide.md) 核对。自动化测试使用backend/tests/fixtures的固定工作簿，独立于用户正在维护的planAI样例。

时刻表显示补充：到达/出发列缩窄至约原宽的一半。筛选区在“车站选择”前增加线路选择（默认所有线路）；切换线路自动全选该线路车站，可在“车站选择”进一步微调。线路与勾选状态支持刷新和独立页/Dock恢复。原有车站上/下行、列车到达/出发排序与恢复原Excel顺序继续可用；筛选不影响完整草稿的校验、保存或导出范围。

列车到达/出发排序现采用三级取值：所选站目标时刻 → 该站另一到发时刻 → 未经过该站时沿所选线路双向查找最近可用站时刻。各级均按时刻插入同一序列；全部无时刻者置后。同刻先按级别、再按原Excel列序；隐藏站和当前草稿参与检索，切线/编辑失焦会更新排序。

## 运行图绘制（第一阶段已实现）

打开基本图或run时刻表，点击“查看运行图”，在绘图窗口选择线路。run可叠加实际回溯的有效基本图；支持时间范围、车站/列车勾选、站轴逆序、缩放平移、明细和日志。有效草稿可直接预览，保存仍在原时刻表编辑器完成。

第3级列车排序已更正为各线路的NODE_SEQ_OF_LINE邻站检索；车站行排序保持原LINE_IND/NODE_IND约定。完整操作和资料不足排查见[运行图操作指南](docs/train_diagram_guide.md)。多窗口比较、多run/跨日期比较、图上修改和图片/PDF导出仍为后续；多文件导入继续后置。

运行图内展开“车站股道信息与展开”，选择车站并点击“展开本站股道”；也可双击图中站名。占用绘图用于人工核对，自动股道冲突分析仍后续。

2026-10-25校验更正：_G按同一BaseTT中该站所有所属线路的上下行到发线/正线做OR判断，不检查股道编号顺序。列车SEQ可任意正整数起号、任意源表行序，同车仍须唯一连续；独立于_G/时刻的错误校验，保持源编号与行位置。

## 股道自动修复

基本图/run预检缺少_G列时按车次报错，可直接在预检结果打开“修复股道信息”，按列车、线路、UB/DB勾选并自动补列和分配，随后重新预检。共用时刻表编辑器也支持生成股道草稿，再校验保存。详细规则、占用区间边界与限制见[股道修复指南](docs/track_repair_guide.md)。

## 2026-10-27：缺失股道与既有冲突分别处理

修复窗口使用“保存/取消”，取消关闭窗口且不应用结果。默认仅补缺失股道，已有分配只检查并告警；开启“修复有冲突的股道分配”后，按窗口列车顺序保留先出现列车，逐个尝试修复后续已选冲突访问。容量不足等分配问题告警，保留失败访问，其余成功结果可继续保存。详见[股道修复指南](docs/track_repair_guide.md)。

## 2026-10-27：股道修复方向互斥与资料未知告警

修复股道时，同一列车同一线路下UB/DB二选一，选择一个自动取消另一个；仍可选择多条线路。所选线路/方向股道资料未知改为告警：跳过无法定位的访问并保留原股道，继续生成其余可修复结果；保留的有效占用仍参与避让。编辑草稿、导入重预检及告警提示已同步，容量不足等分配问题告警并保留失败访问，结构及必要时刻校验独立保留。详见[股道修复指南](docs/track_repair_guide.md)。

## 2026-10-26：小时线与多列车时刻对比

运行图整点小时线改为绿色2px实线加粗，独立于缩放后的分钟刻度。所选列车明细改为全部已选列车按车站对齐、分组并排显示，支持Ctrl增选和明细复选；基本图/run同车次分别列出，同站重复访问、原SEQ、空时刻和跨日日期均保留。点击“明细”加入当前对比并保留已有选择。

## 2026-10-26：通过列车股道标记与滚轮缩放

股道展开图对同刻到发的通过列车直接连接到发边界，并在指定股道上标点；缺失或不能定位的股道以所选线路两方向正线之间的红色三角形标记。鼠标滚轮以当前位置为中心同步缩放两轴，Ctrl+滚轮仅缩放时间轴，Shift+滚轮仅缩放车站轴。操作细节见[运行图指南](docs/train_diagram_guide.md)。

## 2026-10-26：SEQ缺列修复与整车平移

新增“修复SEQ信息”：缺列按车次报错、按有到发时刻的源行从1连续补号、自动重新预检；已有SEQ保留。同时缺G/SEQ先补SEQ再补G。共用时刻表新增“整车时间平移”，支持多列车、正负整数分钟/秒、完整运行线含隐藏站、草稿校验保存。 详见[SEQ修复](docs/sequence_repair_guide.md)与[整车平移](docs/time_shift_guide.md)。


## run运行图保存视图（2026-10-27）

运行图窗口新增“保存当前视图”，可命名保存线路、车站、基本图/run列车、显示范围、高亮、多车明细和绘图高度；分类树在所属run下显示“视图”子节点，点击即可回看。状态与绘图快照持久保存，保留保存时的原图；后续编辑不改变旧视图，保存草稿预览也不提交时刻表。更新代码后重启后端、刷新前端。详见[运行图指南](docs/train_diagram_guide.md)。

run下支持视图、求解日志、延误分析三类子节点，统一页面以三个可折叠小节展示并保存工作区状态。TXT日志文本查看/搜索和可视化接入点、到发延误矩阵/曲线及保存快照已接入，详见[run分析指南](docs/run_analysis_guide.md)。
