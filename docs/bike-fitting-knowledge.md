# RideFit AI 骑姿与 Bike Fitting 知识库

本文档是 RideFit AI 的领域知识库，用于辅助 agent 解释结构化姿态指标和车身标点估算。它不是医疗诊断指南，也不能替代线下专业 bike fitting、3D 动作捕捉、压力垫、足底/锁片评估或医生/物理治疗师评估。

## 1. 使用边界

RideFit AI 当前只使用侧面 2D 视频、MediaPipe 人体关键点、半自动车身标点和用户问卷。它适合做：

- 骑姿初筛：发现明显的坐垫高度、上半身空间、采集质量问题。
- 调整前后对比：同一机位、同一视频规范下比较膝角、髋角、躯干角、肘角变化。
- 可解释报告：把角度、车身估算、用户目标和不适位置转成谨慎建议。

它不适合做：

- 医疗诊断、伤病归因、康复处方。
- 精确判断锁片旋转、足弓支撑、膝盖内外摆、骨盆旋转、左右不对称。
- 给出“最佳竞赛姿势”或“保证不受伤”的结论。
- 仅凭单张图或少量低质量帧做强建议。

## 2. 证据等级

本项目对规则强度分级：

- A 级：系统综述、共识声明、重复出现的动态运动学结论。可以作为主规则。
- B 级：小样本实验、2D/3D 方法学研究、合理但仍需上下文的生物力学结论。可以作为辅助规则。
- C 级：临床/实践经验、症状映射、车手目标解释。必须使用“可能、建议检查、优先复拍”等谨慎表述。
- D 级：当前 2D 侧面视频无法可靠判断的内容。只能提示“需要其他视角或专业评估”。

总体原则：坐垫高度与动态膝角是当前最可靠的 fitting 判断入口；躯干角、把位 reach/drop、肘角和症状解释必须结合目标、柔韧性、训练量、手位、视频质量和车身标点。

## 3. 当前系统输入

### 3.1 姿态指标

当前 app 从 MediaPipe Pose 的人体关键点计算：

- `knee_max_internal_angle`：膝关节最大伸展内角，定义为 hip-knee-ankle。
- `hip_min_angle`：髋关节最小角，定义为 shoulder-hip-knee。
- `trunk_avg_angle`：躯干平均前倾角，定义为 shoulder-hip 连线相对水平轴的角度。
- `elbow_avg_angle`：肘关节平均内角，定义为 shoulder-elbow-wrist。

注意：

- 许多论文使用 knee flexion angle。当前 app 使用 knee internal angle。
- 近似换算：`knee_internal_angle = 180 - knee_flexion_angle`。
- 25-35 度 knee flexion 约等于 145-155 度 knee internal angle。

### 3.2 视频质量指标

agent 必须使用这些质量字段限制建议强度：

- `quality_level`: `excellent | usable | weak | failed | single_image`
- `frames_analyzed`: 有效姿态帧数量。
- `sampled_frames`: 抽样帧数量。
- `valid_frame_ratio`: 有效帧比例。
- `quality_warnings`: 遮挡、角度、帧数、动作周期不足等提示。

### 3.3 用户问卷

用户上下文会改变解释优先级：

- 车型：公路车、山地车、Gravel、通勤车、室内骑行台。
- 目标：舒适长距离、竞速效率、通勤实用、恢复训练、综合平衡。
- 频率：每周次数、单次时长、训练量。
- 不适：前膝、后膝、腰背、颈肩、手麻、脚麻、坐垫痛。
- 近期改动：坐垫、把立、车架、锁片、鞋、车把、骑行量变化。

### 3.4 车身标点估算

当前半自动标点包括：

- 五通中心 `bottom_bracket`
- 坐垫上沿 `saddle_top`
- 坐垫鼻端 `saddle_nose`
- 车把握持点 `handlebar_contact`
- 前轮轴心 `front_axle`
- 后轮轴心 `rear_axle`

估算量包括：

- `wheelbase_cm`
- `saddle_height_cm`
- `saddle_setback_cm`
- `handlebar_reach_cm`
- `handlebar_drop_cm`

这些估算受透视、镜头角度、标点误差、轮径输入误差影响，只能作为趋势线索，不能替代实际尺量。

## 4. 采集质量优先规则

如果质量不足，agent 必须先要求重拍，不应输出强 fitting 结论。

强制弱化建议的情况：

- `quality_level` 为 `failed`、`weak` 或 `single_image`。
- `frames_analyzed < 20`。
- `valid_frame_ratio < 0.35`。
- 关键点缺失：髋、膝、踝、肩、肘、腕任一关键点经常不可见。
- 不是接近正侧面：车手明显斜向、正面、后方或镜头运动大。
- 脚踝、髋部、手臂或车身关键部位出画。
- 膝角变化范围很小，视频没有覆盖完整踩踏周期。

推荐拍摄规范：

- 10-20 秒。
- 手机固定，接近坐垫高度。
- 正侧面，车手和整车完整入画。
- 光线充足，背景简单。
- 稳定踏频，最好使用室内骑行台。
- 调整前后必须使用同一机位、同一手位、同一阻力/踏频条件。

## 5. 坐垫高度与膝角

### 5.1 证据基础

坐垫高度是当前系统最适合判断的 fitting 变量。相关综述认为，使用动态膝角配置坐垫高度的证据较强；但坐垫高度变化对伤病风险和表现的直接证据仍有限，不能把膝角规则包装成伤病诊断。

常见参考：

- 25-30 度 knee flexion 是较常见的动态膝角设置目标。
- 25-35 度 knee flexion 更适合作为初筛宽区间。
- 换算到本 app 的 knee internal angle，大致是 145-155 度。

本项目为了容忍 2D 视频误差和普通用户拍摄误差，使用更宽的一阶区间：

- `< 140 deg`：伸展不足，坐垫可能偏低。
- `140-155 deg`：一阶参考范围内。
- `> 155 deg`：伸展过多，坐垫可能偏高。
- `< 132 deg` 或 `> 163 deg`：偏离明显，若视频质量可靠，应提高建议优先级。

### 5.2 输出规则

当 `knee_max_internal_angle < 140` 且视频质量至少 `usable`：

- 解释：最低点附近腿部伸展可能不足。
- 建议：尝试升高坐垫 3-5 mm。
- 验证：同一机位复拍，观察膝角和踩踏稳定性。

当 `knee_max_internal_angle > 155` 且视频质量至少 `usable`：

- 解释：最低点附近腿部可能过度伸展。
- 建议：尝试降低坐垫 3-5 mm。
- 验证：同一机位复拍，观察膝角、骨盆稳定性、脚尖下压趋势。

当 `140 <= knee_max_internal_angle <= 155`：

- 解释：坐垫高度通过一阶膝角筛查。
- 不应说“坐垫一定正确”。
- 如果仍有膝痛，提示锁片、足部、膝轨迹、训练量、负荷和前/后视角检查。

## 6. 坐垫前后、KOPS 与膝痛

侧面视频和半自动标点可以粗略估算坐垫后移，但不能直接验证 KOPS 或伤病风险。

谨慎规则：

- `abs(saddle_setback_cm) > 12`：优先提示复查标点和透视，不直接建议大幅移动坐垫。
- 坐垫前后位置会影响髋角、膝关节力矩、身体重心和把位感受。
- KOPS 可作为实践参考，但不应作为科学定案规则。
- 若膝角正常但有前膝/后膝痛，应提示需要检查锁片、训练量、负荷、膝轨迹和前/后视角。

## 7. 髋角与髋部压缩

`hip_min_angle < 45 deg` 可作为髋部压缩提示，但不是强诊断指标。

解释原则：

- 髋角偏小可能来自过低前端、过长 reach、坐垫位置、车架尺码、柔韧性或手位。
- 如果同时存在低躯干角、舒适目标、腰背/髋部不适，应优先检查把位 drop/reach 和身体柔韧性。
- 如果用户目标是竞速且无症状，不能把低髋角自动判定为错误。

建议语气：

- 可以说“髋部空间可能偏紧”。
- 不要说“髋关节受伤”或“车架一定太小”。

## 8. 躯干角、把位 drop/reach 与目标差异

### 8.1 躯干角

`trunk_avg_angle` 越小，通常越接近激进/空气动力姿势；越大，通常越接近直立/舒适姿势。

参考解释：

- `< 25 deg`：偏激进，舒适目标下需要谨慎。
- `25-65 deg`：一般可作为宽泛可用范围。
- `> 65 deg`：较直立，通勤/恢复可接受；竞速目标下可能牺牲空气动力。

### 8.2 把位 drop

`handlebar_drop_cm` 是坐垫上沿到车把握持点的垂直差。

- `> 10 cm`：对普通休闲用户可能偏激进，尤其伴随腰背、颈肩或手部症状。
- `0-10 cm`：需结合目标和柔韧性解释。
- `< 0 cm`：车把高于坐垫，通勤/恢复/舒适场景可接受。

### 8.3 把位 reach

`handlebar_reach_cm` 是五通或参考点到握持点的水平空间估算。受标点和透视影响较大。

- `> 55 cm`：若伴随肘角过直、手麻、颈肩紧张或腰背不适，应优先检查 reach。
- 不应直接说“把立一定太长”，应说“检查把立长度、握把位置、坐垫前后和上半身支撑”。

### 8.4 目标差异

舒适长距离：

- 对低躯干角、大 drop、长 reach、肘角过直更敏感。
- 优先降低持续压力和麻木风险。

竞速效率：

- 低躯干角和较大 drop 可能是主动选择。
- 如果无症状，不要自动判错。
- 仍需警惕膝角明显偏离、手麻、疼痛和姿态不稳定。

通勤实用：

- 更直立的姿态通常合理。
- 不要为了“看起来专业”而建议降低前端。

恢复训练：

- 更保守。
- 有疼痛或伤病史时，优先建议专业评估。

## 9. 肘角、手臂缓冲与手麻

`elbow_avg_angle` 只能作为 reach 和上肢负担的实践线索，不是强证据指标。

- `> 165 deg`：手臂接近伸直，缓冲空间可能不足，可能与 reach 偏长或上肢负担相关。
- `< 130 deg`：手臂弯曲较多，可能是手位、车把类型、车架空间或镜头角度造成。

如果出现手麻、颈肩紧张、手腕不适：

- 优先检查 reach、drop、手位、车把角度、手套/缠带、核心支撑。
- 侧面视频不能判断尺神经/正中神经受压来源。
- 若麻木持续、无力或感觉异常，应建议停止自行调整并咨询专业人士。

## 10. 症状映射

症状只用于调整优先级，不用于诊断。

### 10.1 前膝不适

可能相关因素：

- 坐垫偏低导致膝屈角增加。
- 坐垫过前、训练量增加、低踏频高负荷、爬坡多。
- 锁片位置、足部支撑、膝轨迹。

当前系统可判断：

- 膝角是否明显偏低。
- 侧面坐垫高度是否有明显问题。

当前系统不可判断：

- 髌股关节具体病因、锁片旋转、膝盖内外摆。

### 10.2 后膝不适

可能相关因素：

- 坐垫偏高或腿部过度伸展。
- 腘绳肌/小腿负荷、脚尖下压、训练量变化。

当前系统可判断：

- `knee_max_internal_angle > 155` 时，坐垫偏高假设增强。

### 10.3 腰背/髋部不适

可能相关因素：

- 长时间躯干屈曲、髋部压缩、核心耐受不足。
- 把位过低、reach 过长、坐垫前后和骨盆角度。

当前系统可判断：

- `hip_min_angle`、`trunk_avg_angle`、`handlebar_drop_cm`、`handlebar_reach_cm` 的组合。

### 10.4 颈肩紧张、手麻

可能相关因素：

- 上肢承重过多。
- reach 过长、drop 过大、肘部锁死、手位单一。
- 手套/缠带/车把形状/腕部角度。

当前系统可判断：

- 肘角是否过直。
- 手把相对位置是否可能偏远或偏低。

### 10.5 坐垫痛

可能相关因素：

- 坐垫形状、宽度、倾角、裤垫、骑行时长、骨盆旋转。
- 坐垫高度和前后位置也可能影响压力。

当前系统限制：

- 没有压力垫，不能判断压力分布。
- 只能提示复查坐垫高度/前后/倾角和实际骑行时长。

### 10.6 脚麻、足部或锁片问题

当前 2D 侧面视频能力很有限。

只可提示：

- 如果膝角明显异常，先修正粗大的坐垫高度问题。
- 否则建议检查鞋码、鞋面压力、锁片前后/旋转、足弓支撑和专业评估。

## 11. 组合判断优先级

agent 应优先使用组合规则，而不是单指标机械判断。

| 条件组合 | 优先解释 | 建议 |
| --- | --- | --- |
| 质量差或有效帧少 | 测量不可靠 | 重拍优先 |
| 膝角 < 140 且质量可靠 | 坐垫可能偏低 | 升高 3-5 mm 后复拍 |
| 膝角 > 155 且质量可靠 | 坐垫可能偏高 | 降低 3-5 mm 后复拍 |
| 膝角正常但膝痛 | 侧面膝角筛查不足 | 检查锁片、膝轨迹、训练负荷，多角度或专业评估 |
| 髋角低 + 躯干低 + 舒适目标 | 姿态可能过压缩 | 检查 drop/reach 和柔韧性 |
| 大 drop + 腰背/颈肩/手麻 | 前端可能偏激进 | 考虑小幅提高前端或缩短 reach |
| 长 reach + 肘角过直 | cockpit 可能偏长 | 检查把立、手位、坐垫前后 |
| 躯干低 + 竞速目标 + 无症状 | 可能是目标姿态 | 监测，不自动判错 |
| 坐垫后移估算极端 | 可能标点/透视误差 | 复查标点，不直接移动坐垫 |

## 12. 调整原则

输出建议必须遵守：

- 一次只调整一个变量。
- 坐垫高度每次 3-5 mm。
- 把位或 reach 调整也应小步验证。
- 调整后使用同一机位、同一视频规范复拍。
- 不要同时移动坐垫高度、坐垫前后、把立和车把角度，否则无法判断哪个变量有效。
- 疼痛、麻木、无力、症状持续或加重时，应停止自行调试并寻求专业帮助。

## 13. 本地小模型 fallback 契约

如果上游大模型不可用，本地小模型只做结构化决策，不自由生成医学或 fitting 文案。

允许输出：

- `need_retake`: 是否先重拍。
- `saddle_action`: `raise | lower | keep | unknown`。
- `cockpit_action`: `shorten_reach | reduce_drop | monitor | unknown`。
- `priority`: `quality | saddle | cockpit | symptom | general`。
- `severity`: `info | warning | danger`。

模板层负责把标签转成中文建议。若本地模型与安全规则冲突，安全规则优先。

## 14. 报告写作约束

推荐表达：

- “该指标可能提示……”
- “在当前视频质量下，只能作为方向性参考。”
- “建议小幅调整并复拍验证。”
- “如果症状持续，应咨询专业 fitter 或医疗专业人士。”

禁止表达：

- “确诊”
- “一定是”
- “保证解决”
- “你的车架/坐垫/把立肯定错误”
- “无需专业 fitting”

报告结构建议：

1. 先说明采集质量。
2. 再说明最可靠的指标：膝角和坐垫高度。
3. 再解释上半身空间：髋角、躯干角、肘角、reach/drop。
4. 再结合问卷症状。
5. 最后给一个最小调整步骤和复拍计划。

## 15. 主要依据

- Bini R, Hume PA, Croft JL. Effects of bicycle saddle height on knee injury risk and cycling performance. Sports Medicine, 2011. DOI: 10.2165/11588740-000000000-00000. PubMed: https://pubmed.ncbi.nlm.nih.gov/21615188/
- Bini R, Priego-Quesada J. Methods to determine saddle height in cycling and implications of changes in saddle height in performance and injury risk: A systematic review. Journal of Sports Sciences, 2022. DOI: 10.1080/02640414.2021.1994727. PubMed: https://pubmed.ncbi.nlm.nih.gov/34706617/
- Priego-Quesada JI, Arkesteijn M, Bertucci W, Bini RR, et al. Bicycle Set-Up Dimensions and Cycling Kinematics: A Consensus Statement Using Delphi Methodology. Sports Medicine, 2024. DOI: 10.1007/s40279-024-02100-6. PubMed: https://pubmed.ncbi.nlm.nih.gov/39304615/
- Fonda B, Sarabon N, Li FX. Validity and reliability of different kinematics methods used for bike fitting. Journal of Sports Sciences, 2014. DOI: 10.1080/02640414.2013.868919. University page: https://research.birmingham.ac.uk/en/publications/validity-and-reliability-of-different-kinematics-methods-used-for
- Johnston TE, Baskins TA, Koppel RV, Oliver SA, Stieber DJ, Hoglund LT. The influence of extrinsic factors on knee biomechanics during cycling: a systematic review of the literature. International Journal of Sports Physical Therapy, 2017. DOI: 10.26603/ijspt20171023. PubMed: https://pubmed.ncbi.nlm.nih.gov/29234554/
- Holliday W, Swart J. Anthropometrics, flexibility and training history as determinants for bicycle configuration. Sports Medicine and Health Science, 2021. PMCID: PMC9219349. https://pmc.ncbi.nlm.nih.gov/articles/PMC9219349/
- Streisfeld GM, Bartoszek C, Creran E, Inge B, McShane MD, Johnston T. Relationship Between Body Positioning, Muscle Activity, and Spinal Kinematics in Cyclists With and Without Low Back Pain: A Systematic Review. Sports Health, 2017. DOI: 10.1177/1941738116676260. PubMed: https://pubmed.ncbi.nlm.nih.gov/27784817/
- Sirisena DC, Sim SHS, Lim I, Rajaratnam V. Median and ulnar nerve injuries in cyclists: A narrative review. Biomedicine (Taipei), 2021. DOI: 10.37796/2211-8039.1143. PMCID: PMC8823486. https://pmc.ncbi.nlm.nih.gov/articles/PMC8823486/
- Husband SP, Wainwright B, Wilson F, Crump D, Mockler D, Carragher P, Nugent F, Simms CK. Cycling position optimisation - a systematic review of the impact of positional changes on biomechanical and physiological factors in cycling. Journal of Sports Sciences, 2024. DOI: 10.1080/02640414.2024.2394752.
- Google MediaPipe Pose Landmarker documentation. https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker
