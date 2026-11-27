# 十分格列车运行图绘制和REDAIMS时刻表分析工具

<p align="center">
    <img width="110" height="110" alt="logoNew_small" src="https://github.com/user-attachments/assets/82bdd376-cead-42fc-b33c-dfcb58b2e92c" />
</p>    
<p align="center">
    <a href="https://www.mathworks.com/products/matlab.html">
        <img src="https://img.shields.io/badge/MATLAB-R2020b+-orange.svg?logo=mathworks&logoColor=white" alt="MATLAB" />
    </a>
    <a href="https://www.python.org/">
        <img src="https://img.shields.io/badge/Python-3.8+-blue.svg" alt="Python" />
    </a>
    <a href="Private">
        <img src="https://img.shields.io/badge/License-Proprietary-lightgrey.svg" alt="License" />
    </a>
</p>

## 仓库链接:

HTTPS链接：[https://github.com/netcis-railway/PlotTrainDiagram.git](https://github.com/netcis-railway/PlotTrainDiagram.git)

SSH链接：[git@github.com:netcis-railway/PlotTrainDiagram.git](git@github.com:netcis-railway/PlotTrainDiagram.git)

### Develope log
2026.11.23  新增了GPS data 的可视化和分段编辑等功能，支持gpx, kml, kmz 和 P-Gear csv 格式。 新增了 GPS data 选项，和调度实验数据的”分类管理“属于同一级别（第一级），是个完全独立的数据分析和可视化系统

2026.10.20 代码仓库从netcis0xD/public 迁移到了组织netcis-railway下.

## 1. REDAIMS
调度数据分析和信息管理系统 (Rescheduling Experiment Data Analysis and Information Management System for Railways, REDAIMS-R)是一个基于服务器浏览器(B/S)架构的的面向铁路调度运行方案研究的数据分析和信息管理系统，管理 Excel 基本图与调度结果，逐步提供运行图绘制、人工编辑、统计对比和历史归档。

源代码位于子目录REDAIMS下，详见[REDAIIMS/readme_REDAIMS.md](REDAIMS/readme_REDAIMS.md)


## 2. 十分格列车运行图绘制

参考《列车运行图编制管理规则》（中国铁道出版社 2008年）、《铁路线路设计规范》、《铁路技术管理规程》等行业管理性文件、技术标准与管理办法， 绘制十分格列车运行图的MATLAB作图工具，支持 v3→v3f 格式转换、基本图与调度图对比等功能。以及基于 Python、MATLAB的列车时刻表分析工具。 

[![京沪高铁运行图示例](figures/京沪高铁运行图示例.png)

#### 0 dev版开发备注
@王骞 v4版的作图程序，新建目录 DrawTrainDiagramV4
横轴为一天内的时刻（秒），纵轴为沿线路排列的车站；下行列车以红色表示，上行列车以蓝色表示。

#### 十分格运行图绘制代码功能描述
读取V3f版Excel列车时刻表数据，绘制十分格列车运行图。
核心程序是DrawTrainDigramFunctionV3f.m，用于读取车站及列车到发时刻、线路信息和Seq顺序信息，识别列车运行方向，计算各相邻车站间的等效间距，并绘制指定线路的运行图背景、列车运行线及车次标注。绘图入口通过本文件返回的函数句柄调用。


### 典型调用流程：
读取时刻表 -> 确定时间范围及列车方向 -> 计算站间距 -> 绘制背景坐标 -> 绘制线路运行线 -> 标注车次。详细参数及返回值见各子程序注释。

### 核心子程序：
- DrawTrainDigramFunctionV3f  创建函数接口并注册可调用的子程序。

-  ReadTrainSchedule           读取V3f格式Excel时刻表，返回原始数据及列车、车站数量。

-   GetTrainTimeSegment         根据有效到发时刻确定运行图的起止小时。

-   JudgeUpOrDown               根据相邻车站的时刻先后判断各列车的运行方向。

-   GetStationInterval          统计各相邻车站区间的最小运行时间，供纵轴间距计算使用。

-   DrawBackground              按线路筛选车站，生成车站坐标并绘制运行图网格和坐标轴。

-   DrawDigram                  按时刻绘制全部列车运行线。

-   DrawLineDigram              按指定线路绘制运行线；有Seq时按其排序，否则按时刻排序，并生成图例。

-   MarkTrainNumber             在指定线路的列车起点附近标注车次。

-   parseTime                   将数值或文本格式的时刻转换为秒。

-   IsStationOnLine             判断车站的线路信息是否包含指定线路号。


## 改进计划

@龙麟 计划调整图vs基本图代码（蓝色基本图，红色调度调整计划图）， 保持原有基于v3f版的基础作图程序，补充到DrawTrainDigramFunctionV3f版目录下，也放到这个子目录下，新建一个代码文件(比如 plotTTScheduledvsBase.m)


## 1. 目录结构

```
PlotTrainDiagram/
├── DrawTrainDigramFunctionV3f/    # 函数库与工具（主要工作区）
│   ├── DrawTrainDigramFunctionV3f.m   # 核心绘图函数库
│   ├── DrawV3f.m                      # 原始单时刻表绘图脚本
│   ├── ConvertV3toV3f.m               # 独立 v3→v3f 格式转换脚本
│   ├── test_DrawLineDigramBasevsRescheduled.m  # 对比画图测试脚本
│   └── Train TimeTable final data Metro (version 3).xlsx  # 示例数据
│
└── 画图新版V3F/                    # 参考实现（新版函数库 + 多种画图脚本）
│   ├── DrawTrainDigramFunction_v3f_v5.m  # 新版函数库（功能更全）
│   ├── DrawCompare_v3f.m                 # 计划/实际对比图（参考）
│   ├── AddSeqV3f.m                       # 批量格式转换（参考）
│   └── ...各种测试数据与脚本
│
├── 论文直接画图matlab代码/         # 论文对比运行图一键绘制（基线蓝 + 求解红，自包含）
│   ├── DrawFinalDataCompare.m          # 入口脚本（配置+绘图+存 .fig/.png）
│   ├── DrawTrainDigramFunction_v3f_v5.m# 核心函数库
│   └── README.md                       # 详细使用说明（数据自备，见该 README）
│
├── DrawTrainDiagramV4/              # 参适配V4版excel数据的运行图绘图.
│   ├── readme_v4.md                 # 
```

---

## 新增功能

### 0. 论文对比运行图一键绘制（论文直接画图matlab代码）

自包含文件夹，入口脚本 `DrawFinalDataCompare.m` 一键绘制论文对比运行图：
基线（计划）蓝色 + 求解结果红色，输出 `.fig` 源文件与 `.png` 图片。
数据（`基线.xlsx`、`有平行.xlsx`、`无平行.xlsx`）需自备放在 `最终数据/` 子文件夹，
格式要求与使用说明见该文件夹内 README。

```bash
matlab -batch "run('...\论文直接画图matlab代码\DrawFinalDataCompare.m')"
```

### 1. 基本图与调度图对比绘制

**函数**: `DrawLineDigramBasevsRescheduled`

位于 `DrawTrainDigramFunctionV3f.m`，在同一张运行图上对比绘制基本计划（黑色）和调度计划（红/蓝）。

```matlab
% 函数签名
[StationPosition] = DrawLineDigramBasevsRescheduled( ...
    RAW_base, trainNum_base, ...   % 基本计划 v3f 数据
    RAW_res,  trainNum_res, ...    % 调度计划 v3f 数据
    stationNum, LineID)            % 车站数, 线路号
```

**使用流程**（参考 `test_DrawLineDigramBasevsRescheduled.m`）:

```matlab
% 1. 加载函数库
DrawTrainDigram = DrawTrainDigramFunctionV3f;

% 2. 读取 v3 文件并转换为 v3f（在内存中完成，不需要写文件）
[~, ~, RAW_v3_plan] = xlsread('plan.xlsx');
RAW_plan = ConvertV3toV3f_core(RAW_v3_plan);  % 转换函数见测试脚本

[~, ~, RAW_v3_res] = xlsread('reschedule.xlsx');
RAW_res = ConvertV3toV3f_core(RAW_v3_res);

% 3. 计算数据维度
stationNum = size(RAW_plan, 1) - 1;
trainNum_plan = (size(RAW_plan, 2) - 5) / 4;
trainNum_res  = (size(RAW_res, 2) - 5) / 4;

% 4. 调用对比画图
DrawTrainDigram.DrawLineDigramBasevsRescheduled( ...
    RAW_plan, trainNum_plan, ...
    RAW_res, trainNum_res, ...
    stationNum, '');
```

| 参数 | 说明 |
|---|---|
| `RAW_base` | 基本计划时刻表（v3f 格式 cell 数组） |
| `trainNum_base` | 基本图列车数 |
| `RAW_res` | 调度计划时刻表（v3f 格式 cell 数组） |
| `trainNum_res` | 调度图列车数 |
| `stationNum` | 车站数量 |
| `LineID` | 线路号，`''` 表示全线，`1` 表示线路 1 |

| 返回值 | 说明 |
|---|---|
| `StationPosition` | 各站在 Y 轴上的坐标位置 |

---

### 2. 独立 V3→V3f 格式转换

**脚本**: `ConvertV3toV3f.m`

不依赖任何函数库的独立脚本，将 v3 格式时刻表（每车 3 列：`_A/_D/_G`）转换为 v3f 格式（每车 4 列，新增 `_SEQ` 列）。

```matlab
% 直接运行
run('ConvertV3toV3f');
```

包含两个局部函数：
- `convertV3toV3f_core(RAW_v3)` — 核心转换逻辑
- `rawToDateTime(RAW)` — 时间值转 datetime 格式（用于输出可读 Excel）

---

## 数据格式说明

### v3 格式（旧）

```
| NODE_ID | NODE_CODE | NODE_NAME | 车1_A | 车1_D | 车1_G | 车2_A | 车2_D | 车2_G | ... |
```

- 前 3 列为车站基础信息
- 每辆车占 **3 列**：到达时间 (`_A`)、发车时间 (`_D`)、股道 (`_G`)
- 无 SEQ（停站顺序）列

### v3f 格式（新）

```
| NODE_NAME_SHORT | NODE_ID | NODE_CODE | LINE_IND | NODE_NAME | 车1_A | 车1_D | 车1_G | 车1_SEQ | ... |
```

- 前 5 列为车站基础信息
- 每辆车占 **4 列**：到达、发车、股道、**停站顺序（SEQ）**
- SEQ 列按到发时间升序编号（发车 = 序号 + 0.1）

---

## 函数库参考

`DrawTrainDigramFunctionV3f` 返回一个结构体，包含以下函数句柄：

| 函数 | 功能 |
|---|---|
| `ReadTrainSchedule` | 读取 v3f 格式 Excel 时刻表 |
| `GetTrainTimeSegment` | 获取全表最早/最晚时间 |
| `JudgeUpOrDown` | 判断每列车上下行（1=下行, 2=上行） |
| `GetStationInterval` | 计算区间最小运行时间（Y 轴间距） |
| `DrawBackground` | 绘制背景网格与坐标轴 |
| `DrawDigram` | 绘制列车运行线（下行红/上行蓝） |
| `DrawLineDigram` | 按线路号筛选绘制运行线，支持自定义颜色 |
| `MarkTrainNumber` | 在图上标注列车车次号 |
| **`DrawLineDigramBasevsRescheduled`** | **新增：基本图与调度图对比绘制** |

---

## 配色规则

| 画图模式 | 基本图 | 调度图 | 车次号 |
|---|---|---|---|
| 单时刻表 | 红（下行）/ 蓝（上行） | — | 黑色 |
| 对比图 | **黑色** | 红（下行）/ 蓝（上行） | 黑色 |

---

## 版本历史

- **2026-01-25**: 初始版本，基础绘图功能
- **2026-03**: 新增按线路号筛选、SEQ 排序
- **2026-04**: 新增 v3→v3f 自动转换、车次高亮
- **2026-06**: 新增对比绘图、批量转换工具
- **2026-08**: 完善 `DrawLineDigramBasevsRescheduled` 对比画图函数；新增独立 `ConvertV3toV3f` 脚本；修复空 LineID 处理
- **2026-10**: 新增 `论文直接画图matlab代码/` 自包含文件夹（`DrawFinalDataCompare.m` 一键对比出图 + 使用说明）


