import * as THREE from "three";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { DRACOLoader } from "./vendor/jsm/loaders/DRACOLoader.js";
import { HDRLoader } from "./vendor/jsm/loaders/HDRLoader.js";
import { Sky } from "./vendor/jsm/objects/Sky.js";
import { mergeGeometries } from "./vendor/jsm/utils/BufferGeometryUtils.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { GTAOPass } from "./vendor/jsm/postprocessing/GTAOPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

const $ = id => document.getElementById(id);
const viewport = $("viewport");
const labelsLayer = $("labels-layer");
const pending = $("loading");
const loadingText = $("loading-text");
const loadingBar = $("loading-bar");
const loadingFill = $("loading-fill");
const loadingPct = $("loading-pct");
const dialog = $("knowledge-dialog");
const locationsDialog = $("locations-dialog");
const collegeDialog = $("college-dialog");
const cardDialog = $("card-dialog");
const openLocationsButton = $("open-locations");
const questTravelButton = $("travel-quest");
const navQuestButton = $("nav-quest");
const travelError = $("travel-error");
const locationLabel = $("current-location");
const messages = $("messages");
const choices = $("choices");
const questTitle = $("quest-title");
const questDetail = $("quest-detail");
const questCollegeLabel = $("quest-college");
const questStepLabel = $("quest-step-label");
const questProgressFill = $("quest-progress-fill");
const questNavBtn = $("quest-nav-btn");
const openCardBtn = $("open-card-btn");
const chooseCollegeBtn = $("choose-college");
const distanceLabel = $("distance");
const navStatusBox = $("nav-status");
const navText = $("nav-text");
const cancelNavButton = $("cancel-nav");
const navNotice = $("nav-notice");
const toggleCameraButton = $("toggle-camera");
const toggleLabelsButton = $("toggle-labels");
const toggleQualityButton = $("toggle-quality");
const qualityToast = $("quality-toast");
const qualityToastText = $("quality-toast-text");
const qualityToastClose = $("quality-toast-close");
const todButtons = Array.from(document.querySelectorAll("#tod-switcher button[data-tod]"));

// Minimap & Fullmap DOM
const minimapWidget = $("minimap-widget");
const minimapBody = $("minimap-body");
const minimapCanvas = $("minimap-canvas");
const minimapZoomBtn = $("minimap-zoom");
const minimapCollapseBtn = $("minimap-collapse");
const fullmapCanvas = $("fullmap-canvas");
const fullmapZoomInBtn = $("fullmap-zoom-in");
const fullmapZoomOutBtn = $("fullmap-zoom-out");
const fullmapResetBtn = $("fullmap-reset");
const mapCategoriesEl = $("map-categories");
const mapSearchInput = $("map-search");
const locationDetailCard = $("location-detail-card");
const destinationListEl = $("destination-list");
const collegeGroupsEl = $("college-groups");
const souvenirCanvas = $("souvenir-canvas");
const downloadCardLink = $("download-card");
const retakeCardBtn = $("retake-card");

const start = new THREE.Vector3(326, 0.27, 626);
const globe = new THREE.Vector3(282, 0.27, 610);
const welcome = new THREE.Vector3(242, 0.27, 595);
const GLOBE_CENTER = { x: 287, z: 601 };
const EAST_GATE_AXIS_A = { x: 350, z: 636 };
const EAST_GATE_AXIS_B = { x: 215, z: 582 };

const MAP_CATEGORIES = ["全部", "核心地标", "教学科研", "宿舍生活", "餐饮运动", "迎新报到"];

// Expanded campus landmark directory (landing coordinates sit on walkable exterior paths/plazas)
const CAMPUS_LOCATIONS = [
  {
    id: "east-gate",
    name: "东门",
    category: "核心地标",
    position: start,
    facing: globe,
    anchor: { x: 326, z: 626 },
    labelHeight: 10.5,
    priority: 10,
    keywords: ["校门", "大门", "入口", "安基东路", "公交", "三灶东站"],
    summary: "学校主入口（珠海市金湾区三灶镇安基东路 8 号）。可从珠海站乘城轨至三灶东站，或乘 207、504 路公交至珠海科技学院站。",
    note: "线路班次及临时接驳安排请按出发当天信息复核。"
  },
  {
    id: "east-globe",
    name: "东门地球仪",
    category: "核心地标",
    position: globe,
    facing: { x: 287, z: 601 },
    anchor: { x: 287, z: 601 },
    labelHeight: 11.5,
    priority: 10,
    keywords: ["地球仪", "广场", "标志", "拍照", "材料"],
    summary: "校门中轴标志性景观。迎新报到需携带录取通知书及近期免冠半身白底彩照（同底版 1 寸、2 寸各 4 张）。",
    note: "档案及户口、党团关系等事项按所属学院新生群及入学须知办理。"
  },
  {
    id: "welcome-plaza",
    name: "迎新报到服务区",
    graphKey: "迎新演示点",
    category: "迎新报到",
    position: welcome,
    facing: { x: 224, z: 591 },
    anchor: { x: 242, z: 595 },
    labelHeight: 6.5,
    priority: 10,
    keywords: ["迎新", "报到", "登记", "新生", "咨询", "绿色通道", "演示点"],
    summary: "2026 级普通本科新生集中报到时间为 8 月 22 日至 23 日（办理时段 08:30–18:30 / 18:00）；专升本集中报到为 8 月 26 日。",
    note: "线上未办完手续的同学先在迎新现场办理，具体各学院报到点位以现场指引与学院通知为准。"
  },
  {
    id: "library",
    name: "图书馆",
    category: "核心地标",
    position: new THREE.Vector3(198.6, 0.27, 92.6),
    facing: { x: 221.1, z: 105.6 },
    anchor: { x: 255.0, z: 126.0 },
    labelHeight: 34.0,
    priority: 10,
    keywords: ["图书馆", "自习", "借书", "阅读", "八层"],
    summary: "校园核心学术地标（地上 8 层结构，红砖主体与玻璃中庭）。适合新学期自习查阅文献与校园打卡。",
    note: "开馆时间、入馆权限及座位预约规则请以学校图书馆官网通知为准。"
  },
  {
    id: "mingde",
    name: "明德楼",
    category: "教学科研",
    position: new THREE.Vector3(-62, 0.27, 347.7),
    facing: { x: -39.7, z: 350.3 },
    anchor: { x: 3.2, z: 379.7 },
    labelHeight: 19.0,
    priority: 7,
    keywords: ["明德楼", "第一教学楼", "一教", "上课", "教室"],
    summary: "即第一教学楼，临湖教学主楼之一。课表查询可通过教务系统「选课 → 学生课表查询」查看具体教室。",
    note: "具体课程教室与教学楼分配以教务系统个人课表为准。"
  },
  {
    id: "bowen",
    name: "博文楼",
    category: "教学科研",
    position: new THREE.Vector3(24, 0.27, 66.2),
    facing: { x: 42.6, z: 73.7 },
    anchor: { x: 67.6, z: 94.6 },
    labelHeight: 19.0,
    priority: 7,
    keywords: ["博文楼", "第二教学楼", "二教", "上课", "教室"],
    summary: "即第二教学楼，毗邻图书馆与中心湖区，砖红主体与白色端墙为主要外观特征。",
    note: "各班上课教室及楼层分布以教务系统及学院通知为准。"
  },
  {
    id: "zhishan",
    name: "至善楼",
    category: "教学科研",
    position: new THREE.Vector3(212, 0.27, 288.4),
    facing: { x: 199, z: 310.9 },
    anchor: { x: 172.1, z: 377.5 },
    labelHeight: 19.0,
    priority: 7,
    keywords: ["至善楼", "第三教学楼", "三教", "上课", "教室"],
    summary: "即第三教学楼，位于校园东侧主干道旁，靠近明德楼与东门轴线，浅色列柱外廊与红砖框架相映。",
    note: "具体教学使用安排以教务处课表及学院通知为准。"
  },
  {
    id: "guoxue",
    name: "国学院",
    category: "教学科研",
    position: new THREE.Vector3(-514, 0.27, 362.8),
    facing: { x: -525.3, z: 386.3 },
    anchor: { x: -534.3, z: 443.0 },
    labelHeight: 27.0,
    priority: 6,
    keywords: ["国学院", "传统建筑", "坡檐", "教学楼"],
    summary: "沿水而建的传统坡檐风格楼群，含国学院教学楼及办公楼，兼具文化展示与教学功能。",
    note: "具体开放时段与院系活动安排以校方及学院通知为准。"
  },
  {
    id: "guoxue-pavilion",
    name: "国学院景观阁",
    category: "核心地标",
    position: new THREE.Vector3(-320, 0.27, 158),
    facing: { x: -330, z: 144 },
    anchor: { x: -329.9, z: 144.1 },
    labelHeight: 23.0,
    priority: 8,
    keywords: ["景观阁", "国学院", "七层", "湖景", "打卡"],
    summary: "国学院片区七层叠出檐景观阁，环廊护栏临湖而立，是校园风光标志性取景点之一。",
    note: "内部登阁开放管理规定请以学校现场提示为准。"
  },
  {
    id: "lab-building",
    name: "实验楼",
    category: "教学科研",
    position: new THREE.Vector3(235.7, 0.27, -77.8),
    facing: { x: 233.6, z: -174.4 },
    anchor: { x: 233.6, z: -174.4 },
    labelHeight: 19.0,
    priority: 5,
    keywords: ["实验楼", "实验室", "实训", "科研"],
    summary: "位于图书馆北侧的教学实验楼群，承担各类专业实验与实训课程。",
    note: "实验室安全准入及排课安排以教务处与所属学院通知为准。"
  },
  {
    id: "art-building",
    name: "雅韵楼（音乐舞蹈学院）",
    category: "教学科研",
    position: new THREE.Vector3(-286, 0.27, 1272),
    facing: { x: -333, z: 1225 },
    anchor: { x: -333.2, z: 1224.7 },
    labelHeight: 19.0,
    priority: 5,
    keywords: ["雅韵楼", "艺术楼", "美术", "设计", "音乐", "舞蹈", "音乐舞蹈学院"],
    summary: "位于校园西南翼南二门旁的雅韵楼（音乐舞蹈学院，旧称艺术楼），服务于音乐舞蹈学院等专业教学，右侧紧邻快递中心。",
    note: "具体琴房、画室使用规定以相关学院通知为准。"
  },
  {
    id: "canteen-1",
    name: "第一饭堂",
    category: "餐饮运动",
    position: new THREE.Vector3(-429, 0.27, 760.7),
    facing: { x: -450.1, z: 764.4 },
    anchor: { x: -488.0, z: 756.9 },
    labelHeight: 15.0,
    priority: 8,
    keywords: ["第一饭堂", "知味园", "旧饭", "麦当劳", "一饭", "食堂", "餐厅", "吃饭"],
    summary: "紧邻兰园宿舍区与五环体育馆的大型学生食堂，大悬挑雨棚入口方便日常就餐。",
    note: "具体营业时间与窗口菜品请以学校后勤处及现场公示为准。"
  },
  {
    id: "shanxiangyuan",
    name: "膳香园（新饭）",
    category: "餐饮运动",
    position: new THREE.Vector3(425.0, 0.27, -504.0),
    facing: { x: 388.3, z: -526.3 },
    anchor: { x: 388.3, z: -526.3 },
    labelHeight: 19.0,
    priority: 7,
    keywords: ["膳香园", "新饭", "食堂", "餐厅", "吃饭"],
    summary: "学校官网校园风光展示的主要餐饮场所之一，位于校园北区东侧，玻璃幕墙与外挑屋盖为特色。",
    note: "具体各楼层营业时间及供餐安排以学校后勤处通知为准。"
  },
  {
    id: "gym",
    name: "五环体育馆",
    category: "餐饮运动",
    position: new THREE.Vector3(-166.8, 0.27, 965.6),
    facing: { x: -179.8, z: 988.1 },
    anchor: { x: -193.0, z: 1011.6 },
    labelHeight: 20.5,
    priority: 8,
    keywords: ["五环体育馆", "体育馆", "运动", "体育课", "军训"],
    summary: "校园西南侧大型室内体育场馆。选体育课可在教务系统「自主选课 → 板块课」操作；军训初定 8 月 27 日至 9 月 12 日。",
    note: "场馆开放时段、预约规则与军训具体分队地点以校方及学院通知为准。"
  },
  {
    id: "meiyuan-dorm",
    name: "梅园宿舍区",
    category: "宿舍生活",
    position: new THREE.Vector3(-147.6, 0.27, -31),
    facing: { x: -106.4, z: -8.7 },
    anchor: { x: -135.0, z: -30.0 },
    labelHeight: 22.0,
    priority: 9,
    keywords: ["梅园", "宿舍", "寝室", "四人间", "空调", "床铺"],
    summary: "2026 级普通本科《入学须知》列明空调四人间，住宿费 3000 元/学年（水电费另计），床铺规格 1.9 米 × 0.9 米。",
    note: "自选宿舍预计安排在 8 月 16–18 日，实际楼栋分配以「珠科学声」及学院新生群通知为准。"
  },
  {
    id: "huaide-bldg",
    name: "怀德楼",
    category: "教学实验",
    position: new THREE.Vector3(28.0, 0.27, -250.0),
    facing: { x: 48.0, z: -280.0 },
    anchor: { x: 48.0, z: -280.0 },
    labelHeight: 17.5,
    priority: 7,
    keywords: ["怀德楼", "机电楼", "智能制造", "航空", "实训楼", "机电实验楼"],
    summary: "智能制造与航空学院核心教学与实训楼（机电工程实训楼），位于北区梅园与榕园之间、紫薇路北侧，以橙红砖立面与薄荷绿入口幕墙为标志。",
    note: "具体实验室与办公室楼层分布以学院官网及现场导视牌为准。"
  },
  {
    id: "hongyi-liujiao",
    name: "弘毅楼（六教）",
    category: "教学实验",
    position: new THREE.Vector3(460, 0.27, -441),
    facing: { x: 440, z: -440 },
    anchor: { x: 402.0, z: -386.0 },
    labelHeight: 22.0,
    priority: 8,
    keywords: ["六教", "第六教学楼", "弘毅楼", "新饭", "榕园"],
    summary: "位于膳香园（新饭）东南对侧、敏学楼东北侧与吉林大路围合三角地块内的 E 型双庭院红砖教学楼群，东北侧设「弘毅楼」校徽大字与 2 层米白门厅，西南侧为六教大厅玻璃中庭及网球/篮球场群。",
    note: "具体教室编号及上课安排请以教务系统课表为准。"
  },
  {
    id: "jlu-grad-school",
    name: "吉林大学研究生院（卓越工程师学院）",
    category: "教学科研",
    position: new THREE.Vector3(490, 0.27, -320),
    facing: { x: 514.6, z: -280.6 },
    anchor: { x: 514.6, z: -280.6 },
    labelHeight: 20.0,
    priority: 6,
    keywords: ["研究生院", "吉林大学研究生院", "卓越工程师学院", "四合院"],
    summary: "位于弘毅楼（六教）东南侧的四合院式科研教学楼，浅米白石材与红砖外立面，东侧附设红蓝双色室外篮球场与弧形广场。",
    note: "具体办公与实验室分布以学院官网及现场导视牌为准。"
  },
  {
    id: "track-grandstand",
    name: "田径场看台",
    category: "餐饮运动",
    position: new THREE.Vector3(-685.0, 0.27, 744.75),
    facing: { x: -768.5, z: 744.75 },
    vista: [[-667.35, 3.05, 744.75], [-766, 4.3, 744.75]],
    anchor: { x: -768.5, z: 743.2 },
    labelHeight: 14.0,
    priority: 4,
    keywords: ["田径场看台", "田径场", "操场", "跑道", "体测"],
    summary: "主田径场及西侧看台（中央白色弧形张拉膜主席台），东侧运动区设有北侧 3 片排球场、南侧 6 片篮球场（上 2 下 4），用于晨跑、体测与校运会。",
    note: "早晚锻炼与体育体测安排请以体育科学学院及课表为准。"
  },
  {
    id: "south-gate-one",
    name: "南一门（知行楼）",
    category: "核心地标",
    position: new THREE.Vector3(-756.7, 0.27, 1208.1),
    facing: { x: -746, z: 1195 },
    anchor: { x: -757, z: 1200 },
    vista: [[-766, 3.6, 1215], [-748, 4.6, 1196]],
    labelHeight: 8,
    priority: 5,
    keywords: ["南一门", "南1门", "知行楼", "继续教育学院", "安基东路", "玉兰路", "711", "罗森"],
    summary: "玉兰路南端的校园入口，红色校名碑东侧是七层知行楼。",
    note: "沿玉兰路向北可前往体育场。"
  },
  {
    id: "swimming-pool",
    vista: [[-736, 21, 965], [-665, 4.8, 908]],
    name: "游泳馆",
    category: "餐饮运动",
    position: new THREE.Vector3(-717.4, 0.27, 896.8),
    facing: { x: -664.4, z: 887.4 },
    anchor: { x: -664.4, z: 887.4 },
    labelHeight: 14.0,
    priority: 5,
    keywords: ["游泳馆", "游泳池", "泳池", "游泳"],
    summary: "位于主田径场南侧、竹园北侧的红砖游泳馆，二楼平台并排布置两座 50 米露天泳池。",
    note: "开放时段与入池管理规定以体育科学学院及现场公告为准。"
  },
  {
    id: "west-gate",
    name: "西门",
    category: "核心地标",
    position: new THREE.Vector3(-584, 0.27, 603),
    facing: { x: -590, z: 614 },
    anchor: { x: -590, z: 614 },
    vista: [[-580, 4.6, 625], [-590, 1.75, 610]],
    labelHeight: 5,
    priority: 5,
    keywords: ["西门", "桂园路", "西门岗亭", "田径场北路"],
    summary: "西门位于田径场北侧，可沿人行道前往交流中心广场和国学院。",
    note: "请按现场指引过街。"
  },
  {
    id: "academic-exchange",
    vista: [[-497, 3.4, 212.3], [-479.74, 6.1, 238.07]],
    name: "国际交流中心（学术交流中心）",
    category: "核心地标",
    position: new THREE.Vector3(-491, 0.27, 220),
    facing: { x: -460.0, z: 265.8 },
    anchor: { x: -460.0, z: 265.8 },
    labelHeight: 20.0,
    priority: 4,
    keywords: ["国际交流中心", "学术交流中心", "科技大师讲座", "会议中心", "国学院"],
    summary: "位于西侧国学院园区紫薇路旁，采用中式橙红木门楼与对称双山墙合院格局，常承办学术会议与「科技大师系列讲座」。",
    note: "具体讲座预约与会议开放安排以学校官网及学院通知为准。"
  },
  {
    id: "zhuyuan-dorm",
    name: "竹园",
    category: "宿舍生活",
    position: new THREE.Vector3(-520.0, 0.27, 1005.0),
    facing: { x: -545.0, z: 1030.0 },
    anchor: { x: -535.0, z: 1020.0 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["竹园", "宿舍", "宽带服务点", "竹4", "竹6"],
    summary: "竹园宿舍区（竹1–10栋）位于西南侧，靠近南门小吃街、知行楼（综合楼）与五环体育馆；竹园 4 栋架空层设宿舍宽带服务点，竹 6 一楼可购桶装水票。",
    note: "宿舍均为空调四人间，门禁参考 23:00–06:00，热水 18:00–23:00。"
  },
  {
    id: "rongyuan-dorm",
    name: "榕园",
    category: "宿舍生活",
    position: new THREE.Vector3(543.0, 0.27, -679.6),
    facing: { x: 564.0, z: -760.0 },
    anchor: { x: 564.0, z: -760.0 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["榕园", "宿舍", "新饭", "膳香园", "榕14"],
    summary: "榕园宿舍区紧邻膳香园（新饭）与弘毅楼（六教），东北后方紧邻教师公寓；榕园 14 栋架空层设自助快递柜。",
    note: "宿舍均为空调四人间，具体楼栋分配以学校及学院通知为准。"
  },
  {
    id: "faculty-dorm",
    name: "教师公寓",
    category: "宿舍生活",
    position: new THREE.Vector3(630.0, 0.27, -780.0),
    facing: { x: 656.3, z: -780.0 },
    anchor: { x: 656.3, z: -780.0 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["教师公寓", "教师宿舍", "水云间", "榕园旁"],
    summary: "教师公寓（教师宿舍）位于榕园宿舍区东北侧紧邻位置，校巴环线经「教师公寓 / 榕园 5 栋」站，周边有水云间餐厅。",
    note: "教职工生活区请保持安静，校巴经停站点以“同路行”实时线路为准。"
  },
  {
    id: "songyuan-dorm",
    name: "松园",
    category: "宿舍生活",
    position: new THREE.Vector3(-404.1, 0.27, 517.9),
    facing: { x: -356.5, z: 544.3 },
    anchor: { x: -356.5, z: 544.3 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["松园", "宿舍", "松园3栋", "松1"],
    summary: "松园宿舍区（松1–3栋）位于校园中西部桂园东侧，靠近知味园（旧饭）；松园 1 栋架空层设自助快递柜，松桂社区设团体辅导与心理咨询室。",
    note: "宿舍均为空调四人间，具体楼栋分配以学校及学院通知为准。"
  },
  {
    id: "guiyuan-dorm",
    name: "桂园",
    category: "宿舍生活",
    position: new THREE.Vector3(-509.3, 0.27, 484.6),
    facing: { x: -446.6, z: 490.9 },
    anchor: { x: -446.6, z: 490.9 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["桂园", "宿舍", "卫生服务中心", "桂园7栋", "知味园"],
    summary: "桂园宿舍区（桂1–7栋）靠近知味园（旧饭）与国学院；桂园 7 栋一楼设校内卫生服务中心（门诊 7626120）与 24 小时建行 ATM。",
    note: "桂园 1 栋设自行车修理点，就医与生活服务请以现场公示为准。"
  },
  {
    id: "kangyuan-dorm",
    name: "康园",
    category: "宿舍生活",
    position: new THREE.Vector3(-406.8, 0.27, 841.8),
    facing: { x: -368.2, z: 863.1 },
    anchor: { x: -368.2, z: 863.1 },
    labelHeight: 18.0,
    priority: 4,
    keywords: ["康园", "宿舍", "五环体育馆", "田径场"],
    summary: "康园宿舍区（康1–2栋）位于西南运动片区，紧邻五环体育馆、田径场与知味园（旧饭），校巴环线经康园 2 栋站。",
    note: "宿舍均为空调四人间，具体楼栋分配以学校及学院通知为准。"
  },
  {
    id: "south-gate-two",
    name: "南二门",
    category: "核心地标",
    position: new THREE.Vector3(-478.4, 0.27, 1272.0),
    facing: { x: -489.0, z: 1279.0 },
    anchor: { x: -489.0, z: 1279.0 },
    vista: [[-474.0, 4.2, 1264.0], [-489.0, 2.2, 1280.0]],
    labelHeight: 6.5,
    priority: 6,
    keywords: ["南二门", "南2门", "安基东路", "吉林大路", "快递站", "音乐舞蹈学院"],
    summary: "安基东路与吉林大路交口的南二门，设深红石质门柱、道闸、宽白斑马线及棕榈中分带，东侧紧邻快递站围院与雅韵楼（音乐舞蹈学院）。",
    note: "请走两侧红砖人行通道有序进出校门。"
  },
  {
    id: "golf-range",
    name: "高尔夫球场",
    category: "餐饮运动",
    position: new THREE.Vector3(-121.0, 0.27, 1164.0),
    facing: { x: -80.0, z: 1096.0 },
    anchor: { x: -127.0, z: 1175.0 },
    vista: [[-112.0, 5.2, 1148.0], [-127.0, 2.4, 1175.0]],
    labelHeight: 8.5,
    priority: 6,
    keywords: ["高尔夫", "高尔夫球场", "高尔夫练习场", "打位", "白沙坑", "五环体育馆"],
    summary: "位于五环体育馆东南侧的高尔夫教学练习场，配 16 个标准打位、绿袖方柱廊檐与宽阔绿草球道及肾形白沙坑。",
    note: "开放教学与练习时段请以体育科学学院现场公告为准。"
  }
];

const locationById = new Map(CAMPUS_LOCATIONS.map(l => [l.id, l]));
const locationByName = new Map(CAMPUS_LOCATIONS.map(l => [l.name, l]));

const WATER_VERT = /* glsl */`
#include <fog_pars_vertex>
varying vec3 vWorldPos;

void main() {
  vec4 worldPos = modelMatrix * vec4(position, 1.0);
  vWorldPos = worldPos.xyz;
  vec4 mvPosition = viewMatrix * worldPos;
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}
`;

// Calm campus lake shader: 8 irrational-angle analytic sine waves + 256x256 seamless micro-ripple normal map + distance specular smoothing
const WATER_FRAG = /* glsl */`
#include <fog_pars_fragment>

uniform float uTime;
uniform sampler2D uShoreSDF;
uniform sampler2D uNormalMap;
uniform vec4 uLakeBounds;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uSkyZenith;
uniform vec3 uSkyHorizon;
uniform vec3 uShallowColor;
uniform vec3 uDeepColor;
uniform float uDetail;

varying vec3 vWorldPos;

// 8 irrational-angle analytic sine waves: returns analytic gradient (dh/dx, dh/dz)
vec2 analyticLakeGradient(vec2 xz, float t) {
  vec2 grad = vec2(0.0);

  // Wave 0..3 (broad calm swells)
  vec2 k0 = vec2(0.194, 0.082);
  grad += k0 * (0.011 * cos(dot(k0, xz) + t * 0.41));

  vec2 k1 = vec2(-0.128, 0.315);
  grad += k1 * (0.0085 * cos(dot(k1, xz) - t * 0.53));

  vec2 k2 = vec2(-0.431, -0.267);
  grad += k2 * (0.0058 * cos(dot(k2, xz) + t * 0.67));

  vec2 k3 = vec2(0.562, -0.519);
  grad += k3 * (0.0042 * cos(dot(k3, xz) - t * 0.79));

  if (uDetail > 0.5) {
    // Wave 4..7 (fine calm ripples at irrational angles)
    vec2 k4 = vec2(0.913, 0.641);
    grad += k4 * (0.0026 * cos(dot(k4, xz) + t * 0.97));

    vec2 k5 = vec2(-1.247, 0.988);
    grad += k5 * (0.0019 * cos(dot(k5, xz) - t * 1.13));

    vec2 k6 = vec2(-1.618, -1.532);
    grad += k6 * (0.0013 * cos(dot(k6, xz) + t * 1.29));

    vec2 k7 = vec2(1.414, -2.718);
    grad += k7 * (0.0009 * cos(dot(k7, xz) - t * 1.47));
  }

  return grad;
}

void main() {
  vec2 grad = analyticLakeGradient(vWorldPos.xz, uTime);

  // Two-layer scrolling seamless 256x256 micro-ripple normal map
  vec2 uv1 = vWorldPos.xz * 0.072 + vec2(uTime * 0.013, -uTime * 0.009);
  vec2 uv2 = vec2(vWorldPos.x * 0.114 - vWorldPos.z * 0.068, vWorldPos.x * 0.068 + vWorldPos.z * 0.114)
           + vec2(-uTime * 0.010, uTime * 0.015);
  vec2 micro1 = texture2D(uNormalMap, uv1).xy * 2.0 - 1.0;
  vec2 micro2 = texture2D(uNormalMap, uv2).xy * 2.0 - 1.0;
  grad += (micro1 + micro2) * mix(0.007, 0.012, uDetail);

  // Distance-attenuated specular smoothing to eliminate far aliasing
  float camDist = length(cameraPosition - vWorldPos);
  vec3 rawN = normalize(vec3(-grad.x, 1.0, -grad.y));
  vec3 N = normalize(mix(rawN, vec3(0.0, 1.0, 0.0), smoothstep(35.0, 220.0, camDist)));

  vec3 V = normalize(cameraPosition - vWorldPos);
  vec3 R = reflect(-V, N);
  float NdotV = max(dot(N, V), 0.001);

  vec2 sdfUv = clamp((vWorldPos.xz - uLakeBounds.xy) * uLakeBounds.zw, 0.0, 1.0);
  float shoreNorm = texture2D(uShoreSDF, sdfUv).r;
  float depthFactor = smoothstep(0.02, 0.45, shoreNorm);

  // Smooth trig tint variation (zero grid noise)
  float tintWave = sin(vWorldPos.x * 0.031 + vWorldPos.z * 0.019 + uTime * 0.04)
                 * cos(vWorldPos.x * 0.017 - vWorldPos.z * 0.029);
  vec3 waterBody = mix(uShallowColor, uDeepColor, clamp(depthFactor + tintWave * 0.06, 0.0, 1.0));

  float skyT = pow(clamp(R.y, 0.0, 1.0), 0.58);
  vec3 skyRefl = mix(uSkyHorizon, uSkyZenith, skyT);
  float sunGlow = pow(max(dot(R, normalize(uSunDir)), 0.0), 22.0);
  skyRefl += uSunColor * sunGlow * 0.34;

  // Schlick Fresnel tuned for calm glassy campus lake reflection
  float fresnel = 0.03 + 0.97 * pow(1.0 - NdotV, 5.0);
  vec3 color = mix(waterBody, skyRefl, clamp(fresnel * 0.92 + 0.08, 0.0, 1.0));

  vec3 H = normalize(normalize(uSunDir) + V);
  float specBroad = pow(max(dot(N, H), 0.0), 120.0);
  float specSharp = pow(max(dot(N, H), 0.0), 760.0);
  float distFade = 1.0 - smoothstep(140.0, 420.0, camDist) * 0.6;
  color += uSunColor * (specBroad * 0.14 + specSharp * 1.15) * distFade;

  float shoreRipple = 0.5 + 0.5 * sin(shoreNorm * 82.0 - uTime * 1.8 + tintWave * 1.8);
  float shoreFoam = (1.0 - smoothstep(0.0, 0.045, shoreNorm)) * mix(0.28, 0.62, shoreRipple);
  color = mix(color, mix(uSkyHorizon, vec3(0.92, 0.97, 1.0), 0.45), shoreFoam * 0.38);

  float alpha = mix(0.76, 0.96, clamp(depthFactor + fresnel * 0.5, 0.0, 1.0));
  gl_FragColor = vec4(color, alpha);

  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}
`;

const GUIDE_VERT = /* glsl */`
#include <fog_pars_vertex>
varying vec2 vUv;
void main() {
  vUv = uv;
  vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}
`;

const GUIDE_FRAG = /* glsl */`
#include <fog_pars_fragment>
uniform float uTime;
uniform float uTotalLen;
uniform vec3 uColorCore;
uniform vec3 uColorEdge;
uniform vec3 uColorPulse;
varying vec2 vUv;

void main() {
  float across = abs(vUv.y - 0.5) * 2.0;
  float softEdge = exp(-across * across * 3.8) * smoothstep(1.0, 0.72, across);
  float spine = smoothstep(0.38, 0.06, across);

  float chevPhase = fract((vUv.x - uTime * 4.4) / 3.2 + across * 0.42);
  float chevron = smoothstep(0.52, 0.80, chevPhase) * smoothstep(0.98, 0.85, chevPhase) * smoothstep(0.88, 0.15, across);

  float pulse = pow(0.5 + 0.5 * sin(vUv.x * 0.39 - uTime * 3.6), 5.0);
  float endFade = smoothstep(0.0, 1.0, vUv.x) * smoothstep(0.0, 2.2, max(0.0, uTotalLen - vUv.x));

  vec3 col = mix(uColorEdge, uColorCore, clamp(spine + chevron * 0.65, 0.0, 1.0));
  col += uColorPulse * (chevron * 0.75 + pulse * 0.55) * softEdge;
  col *= 1.35;

  float alpha = clamp((softEdge * 0.62 + spine * 0.35 + chevron * 0.45) * endFade, 0.0, 0.95);
  if (alpha < 0.01) discard;

  gl_FragColor = vec4(col, alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}
`;

const TOD_PRESETS = {
  morning: {
    label: "晴朗上午",
    skyVisible: true,
    sunElev: 25,
    sunAzim: 142,
    sky: { turbidity: 2.6, rayleigh: 1.32, mieCoefficient: 0.0038, mieDirectionalG: 0.80, cloudCoverage: 0.28, cloudDensity: 0.38, showSunDisc: 1 },
    sunColor: "#ffebd0",
    sunIntensity: 2.18,
    hemiSky: "#c5e2ff",
    hemiGround: "#776e63",
    hemiIntensity: 1.22,
    fogColor: "#c4d2db",
    fogDensity: 0.00086,
    bgColor: "#9cc9e6",
    exposure: 0.96,
    envKey: "morning",
    envIntensity: 0.80,
    bloomStrength: 0.14,
    bloomThreshold: 1.65,
    water: { skyZenith: "#2f78c4", skyHorizon: "#b8d4ea", shallow: "#258484", deep: "#0b374d", sun: "#fff4d9" },
    windowGlow: 0,
    lampGlow: 0,
    accentGlow: 0,
    pointIntensity: 0
  },
  sunset: {
    label: "黄金日落",
    skyVisible: true,
    sunElev: 9,
    sunAzim: 245,
    sky: { turbidity: 8.5, rayleigh: 3.1, mieCoefficient: 0.008, mieDirectionalG: 0.86, cloudCoverage: 0.42, cloudDensity: 0.46, showSunDisc: 1 },
    sunColor: "#ff9e58",
    sunIntensity: 2.15,
    hemiSky: "#ffd3a8",
    hemiGround: "#594f47",
    hemiIntensity: 1.12,
    fogColor: "#dca783",
    fogDensity: 0.00112,
    bgColor: "#d69d78",
    exposure: 0.94,
    envKey: "sunset",
    envIntensity: 0.68,
    bloomStrength: 0.10,
    bloomThreshold: 1.4,
    water: { skyZenith: "#5a6ea8", skyHorizon: "#efaa78", shallow: "#266e72", deep: "#102e42", sun: "#ffb06a" },
    windowGlow: 0.35,
    lampGlow: 0.95,
    accentGlow: 0.6,
    pointIntensity: 6
  },
  night: {
    label: "校园夜景",
    skyVisible: false,
    sunElev: 32,
    sunAzim: 210,
    sky: { turbidity: 2.0, rayleigh: 0.5, mieCoefficient: 0.002, mieDirectionalG: 0.70, cloudCoverage: 0, cloudDensity: 0, showSunDisc: 0 },
    sunColor: "#7ea6e0",
    sunIntensity: 0.55,
    hemiSky: "#263c66",
    hemiGround: "#131b26",
    hemiIntensity: 0.52,
    fogColor: "#0b1628",
    fogDensity: 0.00085,
    bgColor: "#08111f",
    exposure: 1.12,
    envKey: "morning",
    envIntensity: 0.16,
    bloomStrength: 0.26,
    bloomThreshold: 0.92,
    water: { skyZenith: "#0c1c36", skyHorizon: "#1c3356", shallow: "#113745", deep: "#061624", sun: "#9cbfff" },
    windowGlow: 0.55,
    lampGlow: 2.5,
    accentGlow: 2.2,
    pointIntensity: 22
  }
};

let renderer;
try {
  renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: "high-performance",
    preserveDrawingBuffer: true
  });
} catch {
  pending.textContent = "此浏览器暂时无法打开 3D 场景，可先使用问答助手。";
}
if (renderer) startGame(renderer);
else $("ask").addEventListener("click", () => { location.href = "../index.html"; });

function startGame(gl) {
  const mobile = matchMedia("(pointer:coarse)").matches || innerWidth <= 690;
  let qualityMode = mobile ? "smooth" : "high";
  let cameraMode = "third"; // "third" | "first"
  let currentTod = "morning";

  gl.outputColorSpace = THREE.SRGBColorSpace;
  gl.toneMapping = THREE.ACESFilmicToneMapping;
  gl.toneMappingExposure = TOD_PRESETS.morning.exposure;
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = THREE.PCFShadowMap;
  gl.shadowMap.autoUpdate = false;
  gl.shadowMap.needsUpdate = true;
  gl.domElement.setAttribute("aria-label", "第三人称校园探索画面");
  viewport.append(gl.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(TOD_PRESETS.morning.bgColor);
  scene.fog = new THREE.FogExp2(TOD_PRESETS.morning.fogColor, TOD_PRESETS.morning.fogDensity);

  const camera = new THREE.PerspectiveCamera(61, 1, 0.2, 5500);
  const sky = new Sky();
  // Soft HDR shoulder on sky dome so Preetham sunDisc/horizon radiance never floods UnrealBloomPass
  sky.material.fragmentShader = sky.material.fragmentShader.replace(
    "gl_FragColor = vec4( texColor, 1.0 );",
    "texColor = texColor / ( 1.0 + texColor * 0.55 );\n\t\t\tgl_FragColor = vec4( texColor, 1.0 );"
  );
  sky.material.needsUpdate = true;
  sky.scale.setScalar(8000);
  sky.frustumCulled = false;
  scene.add(sky);

  // --- Cinematic Post-Processing Pipeline (High Quality: RenderPass -> GTAOPass -> UnrealBloomPass -> OutputPass) ---
  const supportsHalfFloatRT = gl.capabilities.isWebGL2 && (
    gl.extensions.has("EXT_color_buffer_half_float") || gl.extensions.has("EXT_color_buffer_float")
  );
  if (!supportsHalfFloatRT) qualityMode = "smooth";
  let usePostProcessing = qualityMode === "high" && supportsHalfFloatRT;
  const initW = Math.max(1, viewport.clientWidth || innerWidth || 1280);
  const initH = Math.max(1, viewport.clientHeight || innerHeight || 720);
  const composerDepthTex = new THREE.DepthTexture(initW, initH);
  composerDepthTex.format = THREE.DepthStencilFormat;
  composerDepthTex.type = THREE.UnsignedInt248Type;
  const composerTarget = new THREE.WebGLRenderTarget(initW, initH, {
    type: THREE.HalfFloatType,
    depthTexture: composerDepthTex,
    samples: 0
  });
  const composer = new EffectComposer(gl, composerTarget);
  const renderPass = new RenderPass(scene, camera);
  const gtaoPass = new GTAOPass(scene, camera, Math.max(1, Math.round(initW * 0.38)), Math.max(1, Math.round(initH * 0.38)));
  // Reuse main RenderPass depthTexture so GTAOPass skips a second full-scene G-buffer render
  gtaoPass.setGBuffer(composerTarget.depthTexture);
  gtaoPass.output = GTAOPass.OUTPUT.Default;
  gtaoPass.blendIntensity = 0.78;
  gtaoPass.updateGtaoMaterial({
    radius: 1.65,
    distanceExponent: 1.70,
    thickness: 1.35,
    distanceFallOff: 0.88,
    scale: 1.15,
    samples: 4,
    screenSpaceRadius: false
  });
  gtaoPass.updatePdMaterial({
    lumaPhi: 8,
    depthPhi: 2.2,
    normalPhi: 3.0,
    radius: 5,
    rings: 1,
    samples: 4
  });
  const bloomPass = new UnrealBloomPass(
    new THREE.Vector2(Math.max(1, Math.round(initW * 0.28)), Math.max(1, Math.round(initH * 0.28))),
    TOD_PRESETS.morning.bloomStrength,
    0.28,
    TOD_PRESETS.morning.bloomThreshold
  );
  const outputPass = new OutputPass();
  composer.addPass(renderPass);
  composer.addPass(gtaoPass);
  composer.addPass(bloomPass);
  composer.addPass(outputPass);

  function renderFrame() {
    meadow?.update();
    if (usePostProcessing) {
      try {
        composer.render();
        return;
      } catch (err) {
        console.warn("Post-processing failed, falling back to direct render:", err);
        usePostProcessing = false;
        qualityMode = "smooth";
        if (toggleQualityButton) {
          toggleQualityButton.setAttribute("aria-pressed", "false");
          toggleQualityButton.textContent = "画质: 流畅";
        }
      }
    }
    gl.render(scene, camera);
  }

  gl.domElement.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    showQualityToast("检测到 WebGL 图形上下文重置，正在尝试恢复（可尝试切换「画质: 流畅」或刷新页面）");
  });
  gl.domElement.addEventListener("webglcontextrestored", () => {
    applyQuality("smooth");
    gl.shadowMap.needsUpdate = true;
    showQualityToast("已恢复 3D 渲染（已自动切换为流畅模式）");
  });

  const sun = new THREE.DirectionalLight(TOD_PRESETS.morning.sunColor, TOD_PRESETS.morning.sunIntensity);
  sun.castShadow = true;
  sun.shadow.camera.near = 10;
  sun.shadow.camera.far = 650;
  sun.shadow.bias = -0.00035;
  sun.shadow.normalBias = 0.032;
  sun.shadow.mapSize.set(2048, 2048);
  const hemi = new THREE.HemisphereLight(TOD_PRESETS.morning.hemiSky, TOD_PRESETS.morning.hemiGround, TOD_PRESETS.morning.hemiIntensity);
  scene.add(sun, sun.target, hemi);

  const player = new THREE.Group();
  player.position.copy(start);
  scene.add(player);
  const marker = makeMarker();
  scene.add(marker);

  const keys = new Set();
  const timer = new THREE.Timer();
  timer.connect(document);
  const dracoLoader = new DRACOLoader();
  dracoLoader.setDecoderPath("./vendor/jsm/libs/draco/gltf/");
  const loader = new GLTFLoader();
  loader.setDRACOLoader(dracoLoader);
  const hdrLoader = new HDRLoader();

  const bodies = [];
  const water = [];
  const roadMeshes = [];
  const waterMaterials = [];
  const windowMaterials = [];
  const lampMaterials = [];
  const nightAccentMaterials = [];
  const bikeAnchors = [];
  function matchesLowDetail(zone, node) {
    const id = node.userData.osm_id ??
      ((zone.id.endsWith("-dorms") || zone.id === "grad-school" || zone.id === "intl-hotel") ? node.userData.facade_for_osm : undefined);
    if (id != null && zone.osmIds) return zone.osmIds.includes(Number(id));
    return !!node.name && zone.lod0Match.test(node.name);
  }

  const heroZones = [
    {
      id: "grad-school", url: "assets/buildings/grad_school.glb",
      centerX: 515.4, centerZ: -270.3, loadRadius: 235, unloadRadius: 330,
      osmIds: [1306711839], lod0Match: /1306711839/,
      lod0Nodes: [], lod0Bodies: [], heroGroup: null, heroBodies: [], state: "idle"
    },
    {
      id: "intl-hotel", url: "assets/buildings/intl_hotel.glb",
      centerX: -664.2, centerZ: 531.5, loadRadius: 235, unloadRadius: 330,
      osmIds: [20125196], lod0Match: /20125196/,
      lod0Nodes: [], lod0Bodies: [], heroGroup: null, heroBodies: [], state: "idle"
    },
    {
      id: "hongyi-liujiao",
      url: "assets/buildings/hongyi_building.glb",
      centerX: 385,
      centerZ: -385,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /弘毅楼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "library",
      osmIds: [20125294],
      url: "assets/buildings/library_building.glb",
      centerX: 256,
      centerZ: 126,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /珠海科技学院图书馆/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "guoxue",
      osmIds: [20125195, 20125186, 20125182, 1469345056],
      url: "assets/buildings/guoxue_building.glb",
      centerX: -505,
      centerZ: 340,
      loadRadius: 360,
      unloadRadius: 500,
      lod0Match: /^(国学院教学楼|国际交流中心|健康学院|体育与健康学院教学楼|国学院景观阁)/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "mingde",
      osmIds: [9241371],
      url: "assets/buildings/mingde_building.glb",
      centerX: 0,
      centerZ: 358,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^明德楼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "bowen",
      osmIds: [633679400],
      url: "assets/buildings/bowen_building.glb",
      centerX: 63,
      centerZ: 116,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^博文楼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "zhishan",
      osmIds: [1306620026],
      url: "assets/buildings/zhishan_building.glb",
      centerX: 147,
      centerZ: 369,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^至善楼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "minxue-shiyan",
      osmIds: [1306620025],
      url: "assets/buildings/minxue_building.glb",
      centerX: 232,
      centerZ: -159,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /1306620025/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "yayun-yinyue",
      osmIds: [1306711849],
      url: "assets/buildings/yayun_building.glb",
      centerX: -338,
      centerZ: 1208,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^雅韵楼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "wuhuan-gym",
      osmIds: [170277511],
      url: "assets/buildings/wuhuan_gym.glb",
      centerX: -205,
      centerZ: 1011,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^五环体育馆/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "jiufan-canteen",
      osmIds: [170640776],
      url: "assets/buildings/jiufan_canteen.glb",
      centerX: -495,
      centerZ: 767,
      loadRadius: 300,
      unloadRadius: 440,
      lod0Match: /^第一饭堂/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "shanxiang-canteen",
      osmIds: [1306711848],
      url: "assets/buildings/shanxiang_canteen.glb",
      centerX: 328,
      centerZ: -564,
      loadRadius: 300,
      unloadRadius: 440,
      lod0Match: /^新饭/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "huide-west",
      osmIds: [1469350840],
      url: "assets/buildings/huide_west.glb",
      centerX: 8,
      centerZ: -288,
      loadRadius: 300,
      unloadRadius: 440,
      lod0Match: /怀德楼.*西段/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "huide-east",
      osmIds: [1469350841],
      url: "assets/buildings/huide_east.glb",
      centerX: 62,
      centerZ: -326,
      loadRadius: 300,
      unloadRadius: 440,
      lod0Match: /怀德楼.*东翼/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "meiyuan-dorms",
      osmIds: [665161073, 665161074, 665161075, 665161076, 665161077, 665161078],
      url: "assets/buildings/meiyuan_dorms.glb",
      centerX: -209,
      centerZ: 108,
      loadRadius: 360,
      unloadRadius: 500,
      lod0Match: /^梅园\d+栋/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "guiyuan-dorms",
      osmIds: [635574388, 665161065, 665161066, 665161068, 665161069, 665161071, 665161072],
      url: "assets/buildings/guiyuan_dorms.glb",
      centerX: -422,
      centerZ: 443,
      loadRadius: 360,
      unloadRadius: 500,
      lod0Match: /^桂园\d+栋/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "rongyuan-west-dorms",
      osmIds: [20125282, 20125283, 20125284, 20125285, 20125286, 20125287, 665161079, 665161080, 665161081, 665161082],
      url: "assets/buildings/rongyuan_west_dorms.glb",
      // One GLB, two groups of dorms with separate approach zones.
      centerX: -6,
      centerZ: -138,
      secondCenter: [525, -710],
      loadRadius: 380,
      unloadRadius: 520,
      lod0Match: /^榕园([1-9]|10)栋/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "rongyuan-east-dorms",
      osmIds: [665161086, 665161087, 665161088, 665161089],
      url: "assets/buildings/rongyuan_east_dorms.glb",
      centerX: 187,
      centerZ: -455,
      loadRadius: 360,
      unloadRadius: 500,
      lod0Match: /^榕园1[1-4]栋/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "zhuyuan-dorms",
      osmIds: [1015267948, 1015267949, 1015267950, 1015267951, 1314976404, 1314976405, 1314976406, 1314976407, 1314976408, 1314976409, 1314976410, 1469350845],
      url: "assets/buildings/zhuyuan_dorms.glb",
      centerX: -508,
      centerZ: 1008,
      loadRadius: 380,
      unloadRadius: 520,
      lod0Match: /^(竹园|康园)\d+栋/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "youyong-guan",
      osmIds: [1469350849],
      url: "assets/buildings/youyong_guan.glb",
      centerX: -662.2,
      centerZ: 871.3,
      loadRadius: 300,
      unloadRadius: 440,
      // Keep the separate water shader and combined pool deck visible.
      lod0Match: /^游泳馆[ _]·[ _](窗框与层间线|屋面和入口外构)[ _]1469350849$/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    },
    {
      id: "golf-center",
      url: "assets/buildings/golf_center.glb",
      centerX: -60,
      centerZ: 955,
      loadRadius: 340,
      unloadRadius: 480,
      lod0Match: /^高尔夫教学中心/,
      lod0Nodes: [],
      lod0Bodies: [],
      heroGroup: null,
      heroBodies: [],
      state: "idle"
    }
  ];
  const envMaps = { morning: null, sunset: null };
  let floor, rig;
  let waveUntil = 0;
  let isRidingBike = false;
  const BIKE_MOUNT_RADIUS = 3.2;

  function createRideBikeGroup() {
    const grp = new THREE.Group();
    const tealMat = new THREE.MeshStandardMaterial({ color: "#0fa89e", roughness: 0.36, metalness: 0.35 });
    const darkMat = new THREE.MeshStandardMaterial({ color: "#1e2226", roughness: 0.58, metalness: 0.20 });
    const metalMat = new THREE.MeshStandardMaterial({ color: "#cfd6dc", roughness: 0.30, metalness: 0.72 });
    const _vA = new THREE.Vector3();
    const _vB = new THREE.Vector3();
    const _dir = new THREE.Vector3();
    const _up = new THREE.Vector3(0, 1, 0);
    const addTube = (p0, p1, r, mat) => {
      _vA.set(p0[0], p0[1], p0[2]);
      _vB.set(p1[0], p1[1], p1[2]);
      _dir.subVectors(_vB, _vA);
      const len = _dir.length();
      if (len < 1e-4) return;
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 8), mat);
      m.position.copy(_vA).addScaledVector(_dir, 0.5);
      m.quaternion.setFromUnitVectors(_up, _dir.normalize());
      m.castShadow = true;
      grp.add(m);
    };
    const wR = 0.285;
    for (const wz of [-0.53, 0.53]) {
      const tire = new THREE.Mesh(new THREE.TorusGeometry(wR - 0.032, 0.032, 8, 20), darkMat);
      tire.rotation.y = Math.PI * 0.5;
      tire.position.set(0, wR, wz);
      tire.castShadow = true;
      grp.add(tire);
      const rim = new THREE.Mesh(new THREE.TorusGeometry(wR - 0.062, 0.014, 6, 16), metalMat);
      rim.rotation.y = Math.PI * 0.5;
      rim.position.set(0, wR, wz);
      grp.add(rim);
      addTube([-0.055, wR, wz], [0.055, wR, wz], 0.026, metalMat);
      for (let i = 0; i < 6; i++) {
        const a = (i * Math.PI) / 3;
        addTube([0, wR, wz], [0, wR + Math.sin(a) * (wR - 0.065), wz + Math.cos(a) * (wR - 0.065)], 0.007, metalMat);
      }
    }
    const mud = new THREE.Mesh(new THREE.TorusGeometry(wR + 0.022, 0.016, 5, 10, Math.PI * 0.95), tealMat);
    mud.rotation.y = Math.PI * 0.5;
    mud.rotation.z = -Math.PI * 0.85;
    mud.position.set(0, wR, -0.53);
    grp.add(mud);
    addTube([0, 0.27, -0.10], [0, 0.71, -0.22], 0.024, tealMat);
    addTube([0, 0.27, -0.10], [0, 0.62, 0.37], 0.026, tealMat);
    addTube([0, 0.56, -0.18], [0, 0.80, 0.32], 0.020, tealMat);
    addTube([0, 0.62, 0.37], [0, 0.80, 0.32], 0.024, tealMat);
    for (const sx of [-0.045, 0.045]) {
      addTube([sx, 0.62, 0.37], [sx, wR, 0.53], 0.015, tealMat);
      addTube([sx * 0.5, 0.27, -0.10], [sx, wR, -0.53], 0.014, tealMat);
      addTube([sx * 0.5, 0.64, -0.20], [sx, wR, -0.53], 0.013, tealMat);
    }
    addTube([0, 0.71, -0.22], [0, 0.82, -0.25], 0.016, metalMat);
    const saddle = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.055, 0.25), darkMat);
    saddle.position.set(0, 0.84, -0.26);
    saddle.rotation.x = 0.08;
    grp.add(saddle);
    addTube([0, 0.80, 0.32], [0, 0.93, 0.30], 0.018, metalMat);
    addTube([-0.22, 0.93, 0.30], [0.22, 0.93, 0.30], 0.015, metalMat);
    addTube([-0.22, 0.93, 0.30], [-0.27, 0.92, 0.24], 0.018, darkMat);
    addTube([0.22, 0.93, 0.30], [0.27, 0.92, 0.24], 0.018, darkMat);
    addTube([0, 0.62, 0.37], [0, 0.68, 0.50], 0.012, metalMat);
    const basketBase = new THREE.Mesh(new THREE.BoxGeometry(0.29, 0.015, 0.23), metalMat);
    basketBase.position.set(0, 0.69, 0.52);
    grp.add(basketBase);
    for (const bz of [0.68, 0.87]) {
      addTube([-0.15, bz, 0.40], [0.15, bz, 0.40], 0.008, metalMat);
      addTube([0.15, bz, 0.40], [0.15, bz, 0.64], 0.008, metalMat);
      addTube([0.15, bz, 0.64], [-0.15, bz, 0.64], 0.008, metalMat);
      addTube([-0.15, bz, 0.64], [-0.15, bz, 0.40], 0.008, metalMat);
    }
    for (const [bx, bzz] of [[-0.15, 0.40], [0.15, 0.40], [0.15, 0.64], [-0.15, 0.64]]) {
      addTube([bx, 0.68, bzz], [bx, 0.87, bzz], 0.008, metalMat);
    }
    grp.visible = false;
    return grp;
  }
  const rideBikeGroup = createRideBikeGroup();
  player.add(rideBikeGroup);

  function findNearestBike(maxDist = BIKE_MOUNT_RADIUS) {
    let best = null;
    let bestSq = maxDist * maxDist;
    const px = player.position.x;
    const pz = player.position.z;
    for (let i = 0; i < bikeAnchors.length; i++) {
      const b = bikeAnchors[i];
      const dSq = (b.x - px) ** 2 + (b.z - pz) ** 2;
      if (dSq <= bestSq) {
        bestSq = dSq;
        best = b;
      }
    }
    return best;
  }

  function toggleBikeRide() {
    if (!loaded || dialog.open || locationsDialog.open || collegeDialog.open || cardDialog.open) return false;
    if (isRidingBike) {
      isRidingBike = false;
      rideBikeGroup.visible = false;
      if (rig?.mesh) {
        rig.mesh.position.set(0, 0, 0);
        rig.mesh.rotation.x = 0;
      }
      showNavNotice("已停放青桔单车（校内请规范停放在停车区）。");
      refreshProximity();
      return true;
    }
    const nearBike = findNearestBike();
    if (!nearBike) return false;
    isRidingBike = true;
    rideBikeGroup.visible = true;
    if (rig?.mesh) {
      rig.mesh.position.set(0, 0.44, -0.34);
      rig.mesh.rotation.x = 0.10;
    }
    showNavNotice("已骑上青桔共享单车（2.2× 移动速度），再次按 F 下车。");
    refreshProximity();
    return true;
  }

  function playHeroAnim(name, fadeSec = 0.22) {
    if (!rig?.actions || !rig.actions.has(name)) return;
    const next = rig.actions.get(name);
    if (rig.activeAction === next) return;
    next.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if (rig.activeAction) {
      rig.activeAction.crossFadeTo(next, fadeSec, false);
    }
    rig.activeAction = next;
    rig.activeAnimName = name;
  }

  function triggerHeroWave(durationSec = 2.1) {
    waveUntil = time + durationSec;
    playHeroAnim("Wave", 0.20);
  }

  // Onboarding state (5 steps)
  let onboardingStep = 1;
  let onboardingComplete = false;
  let selectedCollege = null; // { name, day }
  let pendingStep3CollegeSelect = false;
  let activeTopic = "";
  let loaded = false;
  let readyForChoice = false;
  let lastQaMode = "local";
  let lastQaActionCount = 0;
  let yaw = heading(start, globe);
  let pitch = 0.30;
  let fpPitch = -0.04;
  let cameraDistance = 5.65;
  let walkPhase = 0;
  let time = 0;
  let drag = null;
  let lastLanding = CAMPUS_LOCATIONS[0];

  // Shadow snapping state
  let shadowHalfExtent = 90;
  let shadowMapRes = 2048;
  const sunDir = new THREE.Vector3();
  const _sunRight = new THREE.Vector3();
  const _sunUp = new THREE.Vector3();
  const _sunRef = new THREE.Vector3();
  const _snappedTarget = new THREE.Vector3();

  // Streetlamp system
  let lampPositions = [];
  let roadLampCollisions = 0;
  let lampGroup = new THREE.Group();
  lampGroup.name = "ProceduralStreetlamps";
  scene.add(lampGroup);
  let lampGlobeMat = null;
  const lampPool = [];
  for (let i = 0; i < 6; i++) {
    const pt = new THREE.PointLight("#ffb86c", 0, 28, 1.5);
    pt.castShadow = false;
    scene.add(pt);
    lampPool.push(pt);
  }
  let activeLampPoolLimit = qualityMode === "high" ? 6 : 2;
  const _lampRankScratch = [];

  // A* Road Graph & Guide Ribbon state
  let navGraph = null;
  let navNoticeTimer = null;
  let toastTimer = null;
  const navState = {
    active: false,
    name: "",
    goal: new THREE.Vector3(),
    points: [],
    mesh: null,
    material: null
  };

  // 3D Floating Labels state
  let labelsEnabled = true;
  let visibleLabelCount = 0;
  const labelEntries = [];
  let hudSafeRects = [];
  let labelHudDirty = true;
  let labelFrameTick = 0;
  const _projVec = new THREE.Vector3();

  // Minimap & Fullmap state
  const FALLBACK_BOUNDS = { minX: -660, maxX: 520, minZ: -680, maxZ: 1360 };
  const minimapState = {
    ready: false,
    imageLoaded: false,
    image: null,
    bounds: { ...FALLBACK_BOUNDS },
    zoomMode: "follow", // "follow" | "overview"
    collapsed: mobile
  };
  const fullmapState = {
    centerX: 0,
    centerZ: 340,
    scale: 0.34, // CSS px per meter
    selectedId: CAMPUS_LOCATIONS[1].id,
    category: "全部",
    search: "",
    drag: null,
    movedDist: 0,
    pinScreenPositions: []
  };

  // Reusable math/raycast scratch
  const ray = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0);
  const origin = new THREE.Vector3();
  const direction = new THREE.Vector3();
  const desired = new THREE.Vector3();
  const aim = new THREE.Vector3();
  const cameraGoal = new THREE.Vector3();
  const probe = new THREE.Vector3();
  const previous = new THREE.Vector3();
  const cameraPosition = new THREE.Vector3();
  const bbox = new THREE.Box3();

  function heading(from, to) { return Math.atan2(to.x - from.x, to.z - from.z); }

  function makeMarker() {
    const group = new THREE.Group();
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(1.12, 1.37, 40),
      new THREE.MeshBasicMaterial({ color: "#5ff1bd", side: THREE.DoubleSide, transparent: true, opacity: 0.9, depthWrite: false })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.02;
    const arrow = new THREE.Mesh(
      new THREE.ConeGeometry(0.29, 0.48, 4),
      new THREE.MeshBasicMaterial({ color: "#ffe5a1" })
    );
    arrow.rotation.x = Math.PI;
    arrow.position.y = 1.48;
    group.add(ring, arrow);
    group.userData.arrow = arrow;
    return group;
  }

  // --- Byte-level Asset Loading Progress ---
  const assetProgress = {
    campus: { loaded: 0, total: 7311904, done: false },
    street: { loaded: 0, total: 2200000, done: false },
    hero: { loaded: 0, total: 1523000, done: false },
    hdrMorning: { loaded: 0, total: 1118343, done: false },
    hdrSunset: { loaded: 0, total: 1061624, done: false }
  };
  let maxReportedPct = 0;

  function refreshLoadProgress(label) {
    let sumL = 0;
    let sumT = 0;
    let allDone = true;
    for (const item of Object.values(assetProgress)) {
      sumT += item.total;
      sumL += item.done ? item.total : Math.min(item.loaded, item.total);
      if (!item.done) allDone = false;
    }
    const rawPct = allDone ? 100 : Math.min(99, Math.round((sumL / Math.max(1, sumT)) * 100));
    maxReportedPct = Math.max(maxReportedPct, rawPct);
    loadingFill.style.width = maxReportedPct + "%";
    loadingPct.textContent = maxReportedPct + "%";
    loadingBar.setAttribute("aria-valuenow", String(maxReportedPct));
    if (label) loadingText.textContent = label;
  }

  function trackProgress(key) {
    return xhr => {
      if (!xhr) return;
      const entry = assetProgress[key];
      if (xhr.lengthComputable && xhr.total > 0) entry.total = xhr.total;
      else if (xhr.loaded > entry.total) entry.total = Math.round(xhr.loaded * 1.1);
      entry.loaded = xhr.loaded;
      refreshLoadProgress();
    };
  }

  function markAssetDone(key) {
    assetProgress[key].done = true;
    assetProgress[key].loaded = assetProgress[key].total;
    refreshLoadProgress();
  }

  // --- Seamless 256x256 Water Normal Map & 128x128 Shoreline SDF ---
  function createWaterNormalMap(size = 256) {
    const data = new Uint8Array(size * size * 4);
    // Periodic integer-cycle wave components guarantee zero tile seams
    const harmonics = [
      [2, 3, 0.28, 0.4],
      [-3, 2, 0.24, 1.7],
      [4, -5, 0.18, 2.9],
      [-5, -4, 0.16, 0.8],
      [7, 3, 0.12, 4.1],
      [-4, 8, 0.11, 2.2],
      [9, -6, 0.08, 5.0],
      [-8, -9, 0.07, 1.3],
      [11, 5, 0.055, 3.6],
      [-7, 13, 0.05, 0.2],
      [14, -10, 0.04, 4.8],
      [-13, -11, 0.035, 2.6],
      [17, 7, 0.025, 1.1],
      [-9, 16, 0.025, 3.9]
    ];
    const twoPi = Math.PI * 2;
    const invSize = 1 / size;

    for (let y = 0; y < size; y++) {
      const v = y * invSize * twoPi;
      for (let x = 0; x < size; x++) {
        const u = x * invSize * twoPi;
        let gx = 0;
        let gz = 0;
        for (let k = 0; k < harmonics.length; k++) {
          const [mx, mz, amp, phase] = harmonics[k];
          const c = Math.cos(mx * u + mz * v + phase) * amp;
          gx += c * mx;
          gz += c * mz;
        }
        // Gentle ripple slope scale
        gx *= 0.085;
        gz *= 0.085;
        const len = Math.hypot(gx, gz, 1);
        const nx = (-gx / len) * 0.5 + 0.5;
        const ny = (-gz / len) * 0.5 + 0.5;
        const nz = (1 / len) * 0.5 + 0.5;
        const idx = (y * size + x) * 4;
        data[idx] = Math.max(0, Math.min(255, Math.round(nx * 255)));
        data[idx + 1] = Math.max(0, Math.min(255, Math.round(ny * 255)));
        data[idx + 2] = Math.max(0, Math.min(255, Math.round(nz * 255)));
        data[idx + 3] = 255;
      }
    }

    const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat, THREE.UnsignedByteType);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = true;
    tex.anisotropy = Math.min(8, gl.capabilities.getMaxAnisotropy());
    tex.needsUpdate = true;
    return tex;
  }

  const sharedWaterNormalTex = createWaterNormalMap(256);

  function distPointToSegSq2D(px, pz, ax, az, bx, bz) {
    const abx = bx - ax;
    const abz = bz - az;
    const lenSq = abx * abx + abz * abz;
    if (lenSq < 1e-8) return (px - ax) * (px - ax) + (pz - az) * (pz - az);
    const t = Math.max(0, Math.min(1, ((px - ax) * abx + (pz - az) * abz) / lenSq));
    const dx = px - (ax + t * abx);
    const dz = pz - (az + t * abz);
    return dx * dx + dz * dz;
  }

  function createShoreSDF(mesh, texSize = 128, maxDistMeters = 18) {
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    const idxAttr = geom.index;
    const matWorld = mesh.matrixWorld;
    const v = new THREE.Vector3();
    const worldXZ = new Float32Array(posAttr.count * 2);
    const keysArr = new Array(posAttr.count);
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;

    for (let i = 0; i < posAttr.count; i++) {
      v.fromBufferAttribute(posAttr, i).applyMatrix4(matWorld);
      worldXZ[i * 2] = v.x;
      worldXZ[i * 2 + 1] = v.z;
      keysArr[i] = `${Math.round(v.x * 100)},${Math.round(v.z * 100)}`;
      if (v.x < minX) minX = v.x;
      if (v.x > maxX) maxX = v.x;
      if (v.z < minZ) minZ = v.z;
      if (v.z > maxZ) maxZ = v.z;
    }

    if (maxX - minX < 1) maxX = minX + 1;
    if (maxZ - minZ < 1) maxZ = minZ + 1;

    const edgeCount = new Map();
    const triCount = idxAttr ? idxAttr.count / 3 : posAttr.count / 3;
    function addEdge(ia, ib) {
      const ka = keysArr[ia];
      const kb = keysArr[ib];
      if (ka === kb) return;
      const edgeKey = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
      const prev = edgeCount.get(edgeKey);
      if (prev) prev.count++;
      else edgeCount.set(edgeKey, { ia, ib, count: 1 });
    }
    for (let t = 0; t < triCount; t++) {
      const i0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
      const i1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
      const i2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
      addEdge(i0, i1);
      addEdge(i1, i2);
      addEdge(i2, i0);
    }

    const segments = [];
    for (const entry of edgeCount.values()) {
      if (entry.count === 1) {
        const ax = worldXZ[entry.ia * 2];
        const az = worldXZ[entry.ia * 2 + 1];
        const bx = worldXZ[entry.ib * 2];
        const bz = worldXZ[entry.ib * 2 + 1];
        segments.push([
          ax, az, bx, bz,
          Math.min(ax, bx) - maxDistMeters, Math.max(ax, bx) + maxDistMeters,
          Math.min(az, bz) - maxDistMeters, Math.max(az, bz) + maxDistMeters
        ]);
      }
    }

    const data = new Uint8Array(texSize * texSize);
    const spanX = maxX - minX;
    const spanZ = maxZ - minZ;
    const maxSq = maxDistMeters * maxDistMeters;
    for (let row = 0; row < texSize; row++) {
      const pz = minZ + ((row + 0.5) / texSize) * spanZ;
      for (let col = 0; col < texSize; col++) {
        const px = minX + ((col + 0.5) / texSize) * spanX;
        let bestSq = maxSq;
        for (let s = 0; s < segments.length; s++) {
          const seg = segments[s];
          if (px < seg[4] || px > seg[5] || pz < seg[6] || pz > seg[7]) continue;
          const dSq = distPointToSegSq2D(px, pz, seg[0], seg[1], seg[2], seg[3]);
          if (dSq < bestSq) bestSq = dSq;
        }
        const d = Math.sqrt(bestSq);
        data[row * texSize + col] = Math.min(255, Math.round((d / maxDistMeters) * 255));
      }
    }

    const tex = new THREE.DataTexture(data, texSize, texSize, THREE.RedFormat, THREE.UnsignedByteType);
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    tex.unpackAlignment = 1;
    tex.needsUpdate = true;

    return { tex, bounds: new THREE.Vector4(minX, minZ, 1 / spanX, 1 / spanZ) };
  }

  function createWaterMaterial(mesh) {
    const { tex, bounds } = createShoreSDF(mesh, 128, 18);
    const preset = TOD_PRESETS[currentTod];
    const mat = new THREE.ShaderMaterial({
      fog: true,
      transparent: true,
      side: THREE.DoubleSide,
      uniforms: THREE.UniformsUtils.merge([
        THREE.UniformsLib.fog,
        {
          uTime: { value: 0 },
          uShoreSDF: { value: tex },
          uNormalMap: { value: sharedWaterNormalTex },
          uLakeBounds: { value: bounds },
          uSunDir: { value: sunDir.clone() },
          uSunColor: { value: new THREE.Color(preset.water.sun) },
          uSkyZenith: { value: new THREE.Color(preset.water.skyZenith) },
          uSkyHorizon: { value: new THREE.Color(preset.water.skyHorizon) },
          uShallowColor: { value: new THREE.Color(preset.water.shallow) },
          uDeepColor: { value: new THREE.Color(preset.water.deep) },
          uDetail: { value: qualityMode === "high" ? 1.0 : 0.0 }
        }
      ]),
      vertexShader: WATER_VERT,
      fragmentShader: mesh.name.includes("游泳馆") ? WATER_FRAG.replace("vec4(color, alpha)", "vec4(mix(color,vec3(.016,.46,.84),.58),alpha*.63)") : WATER_FRAG
    });
    return mat;
  }

  // --- Streetlamp Network (Multi-head Magnolia Lamps + Strict Road/Globe Collision Rejection) ---
  function hitsAnyMeshSet(x, z, meshEntries, margin = 0) {
    if (!meshEntries.length) return false;
    const probes = margin > 0
      ? [[x, z], [x - margin, z], [x + margin, z], [x, z - margin], [x, z + margin]]
      : [[x, z]];
    for (let i = 0; i < meshEntries.length; i++) {
      const entry = meshEntries[i];
      const b = entry.box;
      if (x < b.min.x - margin || x > b.max.x + margin || z < b.min.z - margin || z > b.max.z + margin) continue;
      for (let p = 0; p < probes.length; p++) {
        const px = probes[p][0];
        const pz = probes[p][1];
        if (px >= b.min.x && px <= b.max.x && pz >= b.min.z && pz <= b.max.z) {
          origin.set(px, 80, pz);
          ray.set(origin, down);
          ray.far = 82;
          if (ray.intersectObject(entry.mesh, true).length > 0) return true;
        }
      }
    }
    return false;
  }

  function inEastGateClearance(x, z) {
    const dxG = x - GLOBE_CENTER.x;
    const dzG = z - GLOBE_CENTER.z;
    if (dxG * dxG + dzG * dzG < 20.0 * 20.0) return true;
    // Central East Gate vehicle corridor axis band
    const dAxisSq = distPointToSegSq2D(
      x, z,
      EAST_GATE_AXIS_A.x, EAST_GATE_AXIS_A.z,
      EAST_GATE_AXIS_B.x, EAST_GATE_AXIS_B.z
    );
    return dAxisSq < 8.5 * 8.5;
  }

  function extractIntersectionNodes(graph) {
    if (!graph?.adj || !graph?.nodesById) return [];
    const intersections = [];
    for (const [id, edges] of graph.adj.entries()) {
      if (edges.length >= 3) {
        const n = graph.nodesById.get(id);
        if (n) intersections.push({ x: n.x, z: n.z });
      }
    }
    return intersections;
  }

  // Only use sites surveyed against this GLB's final paving and existing lights.
  let ceremonialSites = [];

  function createMagnoliaLampGeometries() {
    const poleParts = [];
    const addPart = (geo, tx = 0, ty = 0, tz = 0, rotY = 0, sx = 1, sy = 1, sz = 1) => {
      const g = geo.index ? geo.toNonIndexed() : geo.clone();
      if (sx !== 1 || sy !== 1 || sz !== 1) g.scale(sx, sy, sz);
      if (rotY !== 0) g.rotateY(rotY);
      if (tx !== 0 || ty !== 0 || tz !== 0) g.translate(tx, ty, tz);
      poleParts.push(g);
    };

    // Stepped plinth, tapered shaft, collar & top calyx
    addPart(new THREE.CylinderGeometry(0.18, 0.24, 0.42, 10), 0, 0.21, 0);
    addPart(new THREE.CylinderGeometry(0.13, 0.17, 0.24, 10), 0, 0.54, 0);
    addPart(new THREE.CylinderGeometry(0.065, 0.11, 4.45, 10), 0, 2.88, 0);
    addPart(new THREE.CylinderGeometry(0.115, 0.085, 0.16, 10), 0, 4.18, 0);
    addPart(new THREE.CylinderGeometry(0.14, 0.075, 0.14, 10), 0, 5.15, 0);

    // 4 curved magnolia branch arms + calyx cups
    const armCurve = new THREE.QuadraticBezierCurve3(
      new THREE.Vector3(0, 4.18, 0),
      new THREE.Vector3(0.46, 4.42, 0),
      new THREE.Vector3(0.76, 4.92, 0)
    );
    const armGeo = new THREE.TubeGeometry(armCurve, 8, 0.032, 6, false);
    const cupGeo = new THREE.CylinderGeometry(0.11, 0.055, 0.12, 8);
    for (let k = 0; k < 4; k++) {
      const ang = (k * Math.PI) / 2;
      addPart(armGeo, 0, 0, 0, ang);
      addPart(cupGeo, Math.cos(ang) * 0.76, 4.94, -Math.sin(ang) * 0.76);
    }
    armGeo.dispose();
    cupGeo.dispose();

    // Horizontal banner cross-bars for dual red welcome banners (图03, 08, 16)
    addPart(new THREE.BoxGeometry(1.12, 0.032, 0.032), 0, 3.74, 0);
    addPart(new THREE.BoxGeometry(1.12, 0.032, 0.032), 0, 2.46, 0);

    const poleMerged = mergeGeometries(poleParts, false);
    for (const p of poleParts) p.dispose();

    // Dual crimson-red vertical welcome banners flanking the magnolia pole
    const bannerParts = [];
    for (const bx of [-0.34, 0.34]) {
      const bg = new THREE.BoxGeometry(0.42, 1.24, 0.024).toNonIndexed();
      bg.translate(bx, 3.10, 0);
      bannerParts.push(bg);
    }
    const bannerMerged = mergeGeometries(bannerParts, false);
    for (const bp of bannerParts) bp.dispose();

    // 5 creamy-white magnolia globes (1 center bud + 4 petal globes)
    const globeParts = [];
    const topBud = new THREE.SphereGeometry(0.22, 12, 10).toNonIndexed();
    topBud.scale(0.95, 1.16, 0.95);
    topBud.translate(0, 5.40, 0);
    globeParts.push(topBud);

    const sideOffsets = [
      [0.76, 5.13, 0],
      [-0.76, 5.13, 0],
      [0, 5.13, 0.76],
      [0, 5.13, -0.76]
    ];
    for (const [gx, gy, gz] of sideOffsets) {
      const sb = new THREE.SphereGeometry(0.17, 10, 8).toNonIndexed();
      sb.scale(0.95, 1.12, 0.95);
      sb.translate(gx, gy, gz);
      globeParts.push(sb);
    }
    const globeMerged = mergeGeometries(globeParts, false);
    for (const g of globeParts) g.dispose();

    return { poleGeo: poleMerged, globeGeo: globeMerged, bannerGeo: bannerMerged };
  }

  function createWelcomeBannerTexture() {
    const c = document.createElement("canvas");
    c.width = 128;
    c.height = 384;
    const ctx = c.getContext("2d");
    const grad = ctx.createLinearGradient(0, 0, 0, c.height);
    grad.addColorStop(0, "#c81d25");
    grad.addColorStop(0.5, "#b3161e");
    grad.addColorStop(1, "#961219");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.strokeStyle = "#f2cf78";
    ctx.lineWidth = 5;
    ctx.strokeRect(8, 8, c.width - 16, c.height - 16);
    ctx.fillStyle = "#ffe596";
    ctx.font = "bold 30px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const chars = ["珠", "海", "科", "技", "学", "院", "欢", "迎", "你"];
    for (let i = 0; i < chars.length; i++) {
      ctx.fillText(chars[i], c.width * 0.5, 42 + i * 37);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    return tex;
  }

  function countRoadLampCollisions() {
    let count = 0;
    for (let i = 0; i < lampPositions.length; i++) {
      const { x, z } = lampPositions[i];
      if (inEastGateClearance(x, z) || hitsAnyMeshSet(x, z, roadMeshes, 1.8)) {
        count++;
      }
    }
    return count;
  }

  function rebuildStreetlamps(graph) {
    while (lampGroup.children.length) {
      const child = lampGroup.children[0];
      child.geometry?.dispose();
      if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
      else child.material?.dispose();
      lampGroup.remove(child);
    }

    const intersections = extractIntersectionNodes(graph);
    lampPositions = ceremonialSites.filter(({ x, z }) => {
      const along = (287 - x) * .866 + (601 - z) * .5;
      const lateral = Math.abs((x - 287) * .5 + (601 - z) * .866);
      return along > 32 && along < 206 && lateral >= 14 && lateral <= 26
        && !inEastGateClearance(x, z)
        && !intersections.some(p => Math.hypot(x - p.x, z - p.z) < 7.5)
        && !hitsAnyMeshSet(x, z, roadMeshes, 1.8)
        && !hitsAnyMeshSet(x, z, bodies, .8)
        && !hitsAnyMeshSet(x, z, water, 1.4);
    });
    roadLampCollisions = countRoadLampCollisions();
    if (!lampPositions.length) return;

    const { poleGeo, globeGeo, bannerGeo } = createMagnoliaLampGeometries();
    const poleMat = new THREE.MeshStandardMaterial({
      color: "#dfd8c8",
      metalness: 0.45,
      roughness: 0.38
    });
    const poles = new THREE.InstancedMesh(poleGeo, poleMat, lampPositions.length);
    poles.castShadow = false;
    poles.receiveShadow = true;

    const bannerTex = createWelcomeBannerTexture();
    const bannerMat = new THREE.MeshStandardMaterial({
      map: bannerTex,
      roughness: 0.68,
      metalness: 0.05
    });
    const banners = new THREE.InstancedMesh(bannerGeo, bannerMat, lampPositions.length);
    banners.castShadow = false;
    banners.receiveShadow = true;

    lampGlobeMat = new THREE.MeshStandardMaterial({
      color: "#f6f2e7",
      emissive: new THREE.Color("#ffd485"),
      emissiveIntensity: TOD_PRESETS[currentTod].lampGlow,
      roughness: 0.22,
      metalness: 0.08
    });
    const globes = new THREE.InstancedMesh(globeGeo, lampGlobeMat, lampPositions.length);
    globes.castShadow = false;
    globes.receiveShadow = false;

    const dummy = new THREE.Object3D();
    for (let i = 0; i < lampPositions.length; i++) {
      const { x, z } = lampPositions[i];
      dummy.position.set(x, 0, z);
      dummy.rotation.y = Math.atan2(x - GLOBE_CENTER.x, z - GLOBE_CENTER.z);
      dummy.updateMatrix();
      poles.setMatrixAt(i, dummy.matrix);
      globes.setMatrixAt(i, dummy.matrix);
      banners.setMatrixAt(i, dummy.matrix);
    }
    poles.instanceMatrix.needsUpdate = true;
    globes.instanceMatrix.needsUpdate = true;
    banners.instanceMatrix.needsUpdate = true;
    lampGroup.add(poles, globes, banners);
    updateLampPointLights();
  }

  function updateLampPointLights() {
    const preset = TOD_PRESETS[currentTod];
    const targetIntensity = preset.pointIntensity;
    if (targetIntensity <= 0 || !lampPositions.length) {
      for (let i = 0; i < lampPool.length; i++) lampPool[i].intensity = 0;
      return;
    }
    _lampRankScratch.length = 0;
    const px = player.position.x;
    const pz = player.position.z;
    for (let i = 0; i < lampPositions.length; i++) {
      const lp = lampPositions[i];
      const dx = lp.x - px;
      const dz = lp.z - pz;
      _lampRankScratch.push({ idx: i, dSq: dx * dx + dz * dz });
    }
    _lampRankScratch.sort((a, b) => a.dSq - b.dSq);
    for (let i = 0; i < lampPool.length; i++) {
      if (i < activeLampPoolLimit && i < _lampRankScratch.length) {
        const lp = lampPositions[_lampRankScratch[i].idx];
        lampPool[i].position.set(lp.x, 5.2, lp.z);
        lampPool[i].intensity = targetIntensity;
      } else {
        lampPool[i].intensity = 0;
      }
    }
  }

  // --- Texel-Snapped Hero-Following Directional Shadow ---
  function updateSunShadow() {
    if (!gl.shadowMap.enabled || !sun.castShadow) return;
    const S = shadowHalfExtent;
    const texel = (2 * S) / shadowMapRes;
    const ref = Math.abs(sunDir.y) > 0.99 ? _sunRef.set(1, 0, 0) : _sunRef.set(0, 1, 0);
    _sunRight.crossVectors(ref, sunDir).normalize();
    _sunUp.crossVectors(sunDir, _sunRight).normalize();

    const focus = cinema.active ? takes[cinema.index].target : player.position;
    const rx = Math.round(focus.dot(_sunRight) / texel) * texel;
    const ry = Math.round(focus.dot(_sunUp) / texel) * texel;
    const rz = focus.dot(sunDir);

    _snappedTarget.copy(_sunRight).multiplyScalar(rx)
      .addScaledVector(_sunUp, ry)
      .addScaledVector(sunDir, rz);

    sun.target.position.copy(_snappedTarget);
    sun.position.copy(_snappedTarget).addScaledVector(sunDir, 260);
    sun.target.updateMatrixWorld();

    if (sun.shadow.camera.right !== S) {
      sun.shadow.camera.left = -S;
      sun.shadow.camera.right = S;
      sun.shadow.camera.top = S;
      sun.shadow.camera.bottom = -S;
      sun.shadow.camera.updateProjectionMatrix();
    }
    gl.shadowMap.needsUpdate = true;
  }

  // --- Time-of-Day & Quality Modes ---
  function applyTimeOfDay(presetKey) {
    const preset = TOD_PRESETS[presetKey] || TOD_PRESETS.morning;
    currentTod = presetKey;

    for (const btn of todButtons) {
      btn.setAttribute("aria-pressed", btn.dataset.tod === presetKey ? "true" : "false");
    }

    const phi = THREE.MathUtils.degToRad(90 - preset.sunElev);
    const theta = THREE.MathUtils.degToRad(preset.sunAzim);
    sunDir.setFromSphericalCoords(1, phi, theta).normalize();

    sky.visible = preset.skyVisible;
    const su = sky.material.uniforms;
    su.turbidity.value = preset.sky.turbidity;
    su.rayleigh.value = preset.sky.rayleigh;
    su.mieCoefficient.value = preset.sky.mieCoefficient;
    su.mieDirectionalG.value = preset.sky.mieDirectionalG;
    su.cloudCoverage.value = qualityMode === "high" ? preset.sky.cloudCoverage : 0;
    su.cloudDensity.value = preset.sky.cloudDensity;
    su.showSunDisc.value = preset.sky.showSunDisc;
    su.sunPosition.value.copy(sunDir).multiplyScalar(450000);

    sun.color.set(preset.sunColor);
    sun.intensity = preset.sunIntensity;
    hemi.color.set(preset.hemiSky);
    hemi.groundColor.set(preset.hemiGround);
    hemi.intensity = preset.hemiIntensity;

    scene.background = new THREE.Color(preset.bgColor);
    scene.fog.color.set(preset.fogColor);
    scene.fog.density = preset.fogDensity;
    gl.toneMappingExposure = preset.exposure;
    bloomPass.strength = preset.bloomStrength;
    bloomPass.threshold = preset.bloomThreshold;

    const envRT = envMaps[preset.envKey] || envMaps.morning;
    if (envRT) scene.environment = envRT.texture;
    scene.environmentIntensity = preset.envIntensity;

    for (const wMat of waterMaterials) {
      wMat.uniforms.uSunDir.value.copy(sunDir);
      wMat.uniforms.uSunColor.value.set(preset.water.sun);
      wMat.uniforms.uSkyZenith.value.set(preset.water.skyZenith);
      wMat.uniforms.uSkyHorizon.value.set(preset.water.skyHorizon);
      wMat.uniforms.uShallowColor.value.set(preset.water.shallow);
      wMat.uniforms.uDeepColor.value.set(preset.water.deep);
    }

    for (const entry of windowMaterials) {
      if (preset.windowGlow > 0) {
        entry.mat.emissive.set("#ffd280");
        entry.mat.emissiveIntensity = preset.windowGlow;
      } else {
        entry.mat.emissive.copy(entry.origEmissive);
        entry.mat.emissiveIntensity = entry.origIntensity;
      }
    }

    for (const entry of lampMaterials) {
      if (preset.lampGlow > 0) {
        entry.mat.emissive.set("#ffc678");
        entry.mat.emissiveIntensity = preset.lampGlow;
      } else {
        entry.mat.emissive.copy(entry.origEmissive);
        entry.mat.emissiveIntensity = entry.origIntensity;
      }
    }

    for (const entry of nightAccentMaterials) {
      if (preset.accentGlow > 0) {
        entry.mat.emissive.set("#ffcf87");
        entry.mat.emissiveIntensity = preset.accentGlow;
      } else {
        entry.mat.emissive.copy(entry.origEmissive);
        entry.mat.emissiveIntensity = entry.origIntensity;
      }
    }

    if (lampGlobeMat) {
      lampGlobeMat.emissiveIntensity = preset.lampGlow;
    }

    updateSunShadow();
    updateLampPointLights();
  }

  function applyQuality(mode) {
    qualityMode = mode === "smooth" ? "smooth" : "high";
    const isHigh = qualityMode === "high";
    usePostProcessing = isHigh && supportsHalfFloatRT;
    gtaoPass.enabled = usePostProcessing;
    bloomPass.enabled = usePostProcessing;

    toggleQualityButton.setAttribute("aria-pressed", isHigh ? "true" : "false");
    toggleQualityButton.textContent = isHigh ? "画质: 高画质" : "画质: 流畅";

    gl.setPixelRatio(Math.min(devicePixelRatio, isHigh ? 1.5 : 1.0));
    resize();

    const targetShadows = isHigh || !mobile;
    gl.shadowMap.enabled = targetShadows;
    sun.castShadow = targetShadows;
    const targetRes = isHigh ? 2048 : 1024;
    shadowHalfExtent = isHigh ? 90 : 65;
    if (sun.shadow.mapSize.width !== targetRes) {
      shadowMapRes = targetRes;
      sun.shadow.mapSize.set(targetRes, targetRes);
      sun.shadow.map?.dispose();
      sun.shadow.map = null;
      sun.shadow.needsUpdate = true;
    } else {
      shadowMapRes = targetRes;
    }

    for (const wMat of waterMaterials) {
      wMat.uniforms.uDetail.value = isHigh ? 1.0 : 0.0;
    }

    sky.material.uniforms.cloudCoverage.value = isHigh ? TOD_PRESETS[currentTod].sky.cloudCoverage : 0;
    activeLampPoolLimit = isHigh ? 6 : 2;
    updateSunShadow();
    updateLampPointLights();
  }

  function showQualityToast(msg) {
    qualityToastText.textContent = msg;
    qualityToast.hidden = false;
    labelHudDirty = true;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      qualityToast.hidden = true;
      labelHudDirty = true;
    }, 7000);
  }

  // --- Camera Mode (3rd-person vs 1st-person 1.65 m) ---
  function setCameraMode(mode) {
    cameraMode = mode === "first" ? "first" : "third";
    const isFirst = cameraMode === "first";
    if (rig?.mesh) rig.mesh.visible = !isFirst;
    if (isFirst) fpPitch = THREE.MathUtils.clamp(fpPitch, -1.05, 1.05);
    toggleCameraButton.setAttribute("aria-pressed", isFirst ? "true" : "false");
    toggleCameraButton.innerHTML = isFirst ? '第一人称 <kbd>C</kbd>' : '视角 <kbd>C</kbd>';
    gl.domElement.setAttribute("aria-label", isFirst ? "第一人称校园漫游画面" : "第三人称校园探索画面");
    updateCamera(1);
  }

  // --- A* Road Graph & Glowing Guide Line ---
  async function loadRoadGraph() {
    try {
      const res = await fetch("./assets/campus-road-graph.json", { cache: "no-store" });
      if (!res.ok) return null;
      const data = await res.json();
      if (!data || !Array.isArray(data.nodes) || !Array.isArray(data.edges) || !data.nodes.length) return null;

      const nodesById = new Map();
      const adj = new Map();
      for (const n of data.nodes) {
        nodesById.set(n.id, n);
        adj.set(n.id, []);
      }
      for (const e of data.edges) {
        const na = nodesById.get(e.from);
        const nb = nodesById.get(e.to);
        if (!na || !nb) continue;
        const w = typeof e.weight === "number" && e.weight > 0 ? e.weight : Math.hypot(nb.x - na.x, nb.z - na.z);
        adj.get(e.from).push({ to: e.to, weight: w });
        adj.get(e.to).push({ to: e.from, weight: w });
      }

      const compOf = new Map();
      let compIdx = 0;
      for (const n of data.nodes) {
        if (compOf.has(n.id)) continue;
        const queue = [n.id];
        compOf.set(n.id, compIdx);
        for (let q = 0; q < queue.length; q++) {
          const cur = queue[q];
          for (const edge of adj.get(cur)) {
            if (!compOf.has(edge.to)) {
              compOf.set(edge.to, compIdx);
              queue.push(edge.to);
            }
          }
        }
        compIdx++;
      }

      navGraph = {
        nodes: data.nodes,
        edges: data.edges,
        landmarks: data.landmarks || {},
        nodesById,
        adj,
        compOf
      };
      rebuildStreetlamps(navGraph);
      drawMinimap();
      if (locationsDialog.open) drawFullmap();
      return navGraph;
    } catch {
      return null;
    }
  }

  function findNearestNode(x, z, requiredComp = null) {
    if (!navGraph) return null;
    let best = null;
    let bestSq = Infinity;
    for (const n of navGraph.nodes) {
      if (requiredComp !== null && navGraph.compOf.get(n.id) !== requiredComp) continue;
      const dx = n.x - x;
      const dz = n.z - z;
      const dSq = dx * dx + dz * dz;
      if (dSq < bestSq) {
        bestSq = dSq;
        best = n;
      }
    }
    return best;
  }

  function runAStar(startId, goalId) {
    if (startId === goalId) return [startId];
    const { nodesById, adj } = navGraph;
    const goalNode = nodesById.get(goalId);
    const gScore = new Map([[startId, 0]]);
    const cameFrom = new Map();
    const closed = new Set();

    const heap = [{ id: startId, f: Math.hypot(goalNode.x - nodesById.get(startId).x, goalNode.z - nodesById.get(startId).z) }];
    function push(item) {
      heap.push(item);
      let idx = heap.length - 1;
      while (idx > 0) {
        const parent = (idx - 1) >> 1;
        if (heap[parent].f <= heap[idx].f) break;
        [heap[parent], heap[idx]] = [heap[idx], heap[parent]];
        idx = parent;
      }
    }
    function pop() {
      const top = heap[0];
      const last = heap.pop();
      if (heap.length) {
        heap[0] = last;
        let idx = 0;
        while (true) {
          let smallest = idx;
          const l = idx * 2 + 1;
          const r = idx * 2 + 2;
          if (l < heap.length && heap[l].f < heap[smallest].f) smallest = l;
          if (r < heap.length && heap[r].f < heap[smallest].f) smallest = r;
          if (smallest === idx) break;
          [heap[idx], heap[smallest]] = [heap[smallest], heap[idx]];
          idx = smallest;
        }
      }
      return top;
    }

    while (heap.length) {
      const { id: cur } = pop();
      if (cur === goalId) {
        const path = [cur];
        let step = cur;
        while (cameFrom.has(step)) {
          step = cameFrom.get(step);
          path.push(step);
        }
        path.reverse();
        return path;
      }
      if (closed.has(cur)) continue;
      closed.add(cur);
      const curG = gScore.get(cur);
      for (const edge of adj.get(cur)) {
        if (closed.has(edge.to)) continue;
        const tentative = curG + edge.weight;
        if (tentative < (gScore.get(edge.to) ?? Infinity)) {
          cameFrom.set(edge.to, cur);
          gScore.set(edge.to, tentative);
          const nb = nodesById.get(edge.to);
          const h = Math.hypot(goalNode.x - nb.x, goalNode.z - nb.z);
          push({ id: edge.to, f: tentative + h });
        }
      }
    }
    return null;
  }

  function smoothCornerPoints(pts) {
    if (pts.length <= 2) return pts;
    const out = [pts[0]];
    for (let i = 1; i < pts.length - 1; i++) {
      const a = pts[i - 1];
      const b = pts[i];
      const c = pts[i + 1];
      const d1 = Math.hypot(b.x - a.x, b.z - a.z);
      const d2 = Math.hypot(c.x - b.x, c.z - b.z);
      if (d1 > 2.5 && d2 > 2.5) {
        const cut1 = Math.min(2.2, d1 * 0.25) / d1;
        const cut2 = Math.min(2.2, d2 * 0.25) / d2;
        out.push({ x: b.x - (b.x - a.x) * cut1, z: b.z - (b.z - a.z) * cut1 });
        out.push({ x: b.x + (c.x - b.x) * cut2, z: b.z + (c.z - b.z) * cut2 });
      } else {
        out.push(b);
      }
    }
    out.push(pts[pts.length - 1]);
    return out;
  }

  function buildGuideRibbonGeometry(rawPoints, y = 0.29, halfWidth = 0.55) {
    const dedup = [];
    for (const pt of rawPoints) {
      if (!dedup.length || Math.hypot(pt.x - dedup[dedup.length - 1].x, pt.z - dedup[dedup.length - 1].z) > 0.15) {
        dedup.push(pt);
      }
    }
    if (dedup.length < 2) {
      const base = dedup[0] || { x: 0, z: 0 };
      dedup.push({ x: base.x + 0.5, z: base.z });
    }
    const pts = smoothCornerPoints(dedup);
    const n = pts.length;
    const dist = new Float32Array(n);
    for (let i = 1; i < n; i++) {
      dist[i] = dist[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z);
    }
    const totalLen = dist[n - 1];
    const positions = new Float32Array(n * 2 * 3);
    const uvs = new Float32Array(n * 2 * 2);
    const indices = [];

    for (let i = 0; i < n; i++) {
      const pPrev = pts[Math.max(0, i - 1)];
      const pCurr = pts[i];
      const pNext = pts[Math.min(n - 1, i + 1)];

      let t1x = pCurr.x - pPrev.x, t1z = pCurr.z - pPrev.z;
      const l1 = Math.hypot(t1x, t1z);
      if (l1 > 1e-4) { t1x /= l1; t1z /= l1; }

      let t2x = pNext.x - pCurr.x, t2z = pNext.z - pCurr.z;
      const l2 = Math.hypot(t2x, t2z);
      if (l2 > 1e-4) { t2x /= l2; t2z /= l2; }

      let tx = i === 0 ? t2x : (i === n - 1 ? t1x : t1x + t2x);
      let tz = i === 0 ? t2z : (i === n - 1 ? t1z : t1z + t2z);
      const tl = Math.hypot(tx, tz) || 1;
      tx /= tl; tz /= tl;

      const nx = -tz;
      const nz = tx;
      let miter = 1;
      if (i > 0 && i < n - 1 && l1 > 1e-4 && l2 > 1e-4) {
        const segNx = -t2z;
        const segNz = t2x;
        const denom = Math.max(0.42, nx * segNx + nz * segNz);
        miter = Math.min(2.1, 1 / denom);
      }
      const w = halfWidth * miter;
      const vi = i * 2;
      positions[vi * 3] = pCurr.x + nx * w;
      positions[vi * 3 + 1] = y;
      positions[vi * 3 + 2] = pCurr.z + nz * w;
      positions[(vi + 1) * 3] = pCurr.x - nx * w;
      positions[(vi + 1) * 3 + 1] = y;
      positions[(vi + 1) * 3 + 2] = pCurr.z - nz * w;

      uvs[vi * 2] = dist[i];
      uvs[vi * 2 + 1] = 0;
      uvs[(vi + 1) * 2] = dist[i];
      uvs[(vi + 1) * 2 + 1] = 1;

      if (i < n - 1) {
        const a = vi, b = vi + 1, c = vi + 2, d = vi + 3;
        indices.push(a, b, c, b, d, c);
      }
    }

    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geom.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
    geom.setIndex(indices);
    geom.computeVertexNormals();
    return { geom, totalLen };
  }

  function showNavNotice(text) {
    navNotice.textContent = text;
    navNotice.hidden = false;
    labelHudDirty = true;
    clearTimeout(navNoticeTimer);
    navNoticeTimer = setTimeout(() => {
      navNotice.hidden = true;
      labelHudDirty = true;
    }, 5000);
  }

  function stopNavigation(arrived = false) {
    const prevName = navState.name;
    navState.active = false;
    navState.name = "";
    navState.points = [];
    if (navState.mesh) {
      scene.remove(navState.mesh);
      navState.mesh.geometry.dispose();
      navState.material.dispose();
      navState.mesh = null;
      navState.material = null;
    }
    navStatusBox.hidden = true;
    navText.textContent = "";
    labelHudDirty = true;
    if (arrived && prevName) {
      showNavNotice(`已抵达「${prevName}」`);
      const status = $("travel-status");
      status.textContent = "";
      requestAnimationFrame(() => { status.textContent = `已抵达${prevName}`; });
    }
  }

  function formatEta(meters) {
    const sec = Math.max(1, Math.ceil(meters / 6.1));
    if (sec < 60) return `约 ${sec} 秒`;
    const min = Math.floor(sec / 60);
    const rem = sec % 60;
    return rem ? `约 ${min} 分 ${rem} 秒` : `约 ${min} 分钟`;
  }

  function remainingDistanceAlongPath(px, pz) {
    const pts = navState.points;
    if (pts.length < 2) return Math.hypot(navState.goal.x - px, navState.goal.z - pz);
    let bestSeg = 0;
    let bestSq = Infinity;
    let bestProjX = pts[0].x;
    let bestProjZ = pts[0].z;
    for (let i = 0; i < pts.length - 1; i++) {
      const ax = pts[i].x, az = pts[i].z;
      const bx = pts[i + 1].x, bz = pts[i + 1].z;
      const abx = bx - ax, abz = bz - az;
      const lenSq = abx * abx + abz * abz;
      const t = lenSq > 1e-6 ? Math.max(0, Math.min(1, ((px - ax) * abx + (pz - az) * abz) / lenSq)) : 0;
      const qx = ax + t * abx;
      const qz = az + t * abz;
      const dSq = (px - qx) * (px - qx) + (pz - qz) * (pz - qz);
      if (dSq < bestSq) {
        bestSq = dSq;
        bestSeg = i;
        bestProjX = qx;
        bestProjZ = qz;
      }
    }
    let rem = Math.hypot(pts[bestSeg + 1].x - bestProjX, pts[bestSeg + 1].z - bestProjZ);
    for (let i = bestSeg + 1; i < pts.length - 1; i++) {
      rem += Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z);
    }
    return rem;
  }

  function updateNavigationProgress() {
    if (!navState.active) return;
    const distGoal = Math.hypot(player.position.x - navState.goal.x, player.position.z - navState.goal.z);
    if (distGoal < 6.0) {
      stopNavigation(true);
      return;
    }
    const rem = remainingDistanceAlongPath(player.position.x, player.position.z);
    const label = `导航至 ${navState.name} · 剩余 ${Math.round(rem)} 米 · ${formatEta(rem)}`;
    if (navText.textContent !== label) navText.textContent = label;
  }

  function startNavigation(destination) {
    if (!loaded || !destination) return;
    if (!navGraph) {
      showNavNotice("路网数据暂未就绪，可先使用「传送」快速前往。");
      if (locationsDialog.open) {
        travelError.textContent = "路网导航数据（campus-road-graph.json）暂未就绪，可先点击「传送」前往该地标。";
        travelError.hidden = false;
      }
      return;
    }

    const landmarkId = navGraph.landmarks?.[destination.graphKey || destination.name];
    let goalNode = landmarkId && navGraph.nodesById.get(landmarkId);
    if (!goalNode) goalNode = findNearestNode(destination.position.x, destination.position.z);
    if (!goalNode) {
      showNavNotice("未找到可用路网节点。");
      return;
    }
    const goalComp = navGraph.compOf.get(goalNode.id);
    const startNode = findNearestNode(player.position.x, player.position.z, goalComp);
    if (!startNode) {
      showNavNotice("当前位置附近暂无连通路径。");
      return;
    }

    const nodeIds = runAStar(startNode.id, goalNode.id);
    if (!nodeIds || !nodeIds.length) {
      showNavNotice(`暂未规划出前往「${destination.name}」的路线。`);
      return;
    }

    stopNavigation(false);
    navNotice.hidden = true;

    const rawPts = nodeIds.map(id => {
      const n = navGraph.nodesById.get(id);
      return { x: n.x, z: n.z };
    });

    if (rawPts.length >= 2) {
      const d01 = Math.hypot(rawPts[1].x - rawPts[0].x, rawPts[1].z - rawPts[0].z);
      const dp1 = Math.hypot(rawPts[1].x - player.position.x, rawPts[1].z - player.position.z);
      if (dp1 < d01 && Math.hypot(rawPts[0].x - player.position.x, rawPts[0].z - player.position.z) < 25) {
        rawPts.shift();
      }
    }
    if (Math.hypot(rawPts[0].x - player.position.x, rawPts[0].z - player.position.z) > 1.2) {
      rawPts.unshift({ x: player.position.x, z: player.position.z });
    }
    const lastPt = rawPts[rawPts.length - 1];
    if (Math.hypot(lastPt.x - destination.position.x, lastPt.z - destination.position.z) > 1.5) {
      rawPts.push({ x: destination.position.x, z: destination.position.z });
    }

    const { geom, totalLen } = buildGuideRibbonGeometry(rawPts, 0.29, 0.55);
    const mat = new THREE.ShaderMaterial({
      fog: true,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -4,
      uniforms: THREE.UniformsUtils.merge([
        THREE.UniformsLib.fog,
        {
          uTime: { value: time },
          uTotalLen: { value: totalLen },
          uColorCore: { value: new THREE.Color("#7cffdf") },
          uColorEdge: { value: new THREE.Color("#1098f7") },
          uColorPulse: { value: new THREE.Color("#fff3a8") }
        }
      ]),
      vertexShader: GUIDE_VERT,
      fragmentShader: GUIDE_FRAG
    });

    const mesh = new THREE.Mesh(geom, mat);
    mesh.renderOrder = 3;
    mesh.frustumCulled = false;
    scene.add(mesh);

    navState.active = true;
    navState.name = destination.name;
    navState.goal.copy(destination.position);
    navState.points = rawPts;
    navState.mesh = mesh;
    navState.material = mat;

    navStatusBox.hidden = false;
    labelHudDirty = true;
    updateNavigationProgress();

    if (locationsDialog.open) locationsDialog.close();
    gl.domElement.focus();
    const status = $("travel-status");
    status.textContent = "";
    requestAnimationFrame(() => { status.textContent = `已开始步行导航至${destination.name}`; });
  }

  // --- 15 Colleges & 5-Step Onboarding Flow ---
  function getCollegeGroups() {
    return window.ZhuxiaokeKnowledge?.departments || [
      { day: "8 月 24 日", names: ["金融与贸易学院", "文学院", "商学院", "电子信息工程学院", "物流管理与工程学院", "美术设计与建筑学院"] },
      { day: "8 月 25 日", names: ["计算机学院", "智能制造与航空学院", "音乐舞蹈学院", "生命科学学院", "大数据学院", "旅游与公共管理学院", "健康学院", "外国语学院", "体育科学学院"] }
    ];
  }

  function renderCollegePicker() {
    collegeGroupsEl.replaceChildren();
    const groups = getCollegeGroups();
    for (const group of groups) {
      const wrap = document.createElement("section");
      wrap.className = "college-batch";

      const h3 = document.createElement("h3");
      h3.textContent = `${group.day} 正式选课批次`;
      const tag = document.createElement("span");
      tag.className = "college-batch-tag";
      tag.textContent = `${group.day} 12:00–22:00（${group.names.length} 个学院）`;
      h3.append(tag);

      const grid = document.createElement("div");
      grid.className = "college-grid";
      for (const collegeName of group.names) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "college-btn";
        if (selectedCollege?.name === collegeName) btn.classList.add("is-selected");
        btn.textContent = collegeName;
        btn.addEventListener("click", () => {
          selectedCollege = { name: collegeName, day: group.day };
          renderCollegePicker();
          updateHud();
          if (cardDialog.open) renderSouvenirCard();
          collegeDialog.close();
          if (pendingStep3CollegeSelect) {
            pendingStep3CollegeSelect = false;
            if (!onboardingComplete && onboardingStep === 3) {
              advanceOnboardingTo(4);
              showNavNotice(`已登记「${collegeName}」（${group.day} 选课），请前往梅园宿舍区。`);
            }
          }
        });
        grid.append(btn);
      }

      wrap.append(h3, grid);
      collegeGroupsEl.append(wrap);
    }
  }

  function openCollegeDialog(forStep3 = false) {
    pendingStep3CollegeSelect = forStep3;
    keys.clear();
    renderCollegePicker();
    if (!collegeDialog.open) collegeDialog.showModal();
  }

  function getCurrentStepSpec() {
    const collegeText = selectedCollege
      ? `${selectedCollege.name}正式选课为 ${selectedCollege.day} 12:00–22:00（预选 8 月 22 日 15:00）。`
      : "请先选择所属学院查看选课日（8 月 24 日或 25 日 12:00–22:00）。";

    if (onboardingComplete) {
      return {
        targetLoc: null,
        target: null,
        title: "迎新 5 步导览已完成",
        description: "你已打卡东门、地球仪、迎新服务区、梅园宿舍区与图书馆/饭堂，可随时查看或重新截取 3D 通关纪念卡。",
        interaction: ""
      };
    }

    switch (onboardingStep) {
      case 1:
        return {
          targetLoc: locationById.get("east-gate"),
          target: locationById.get("east-gate").position,
          title: "1/5 · 东门入校迎新",
          description: "熟悉三灶镇安基东路 8 号校门主入口，靠近东门标记后按 E 或点击下方按钮完成首站打卡。",
          interaction: "完成东门入校打卡"
        };
      case 2:
        return {
          targetLoc: locationById.get("east-globe"),
          target: locationById.get("east-globe").position,
          title: "2/5 · 地球仪核对报到材料",
          description: "核对录取通知书 + 同一底版 1 寸/2 寸白底彩照各 4 张（可按 Q 在问答助手内核对清单）。",
          interaction: "核对报到材料"
        };
      case 3:
        return {
          targetLoc: locationById.get("welcome-plaza"),
          target: locationById.get("welcome-plaza").position,
          title: "3/5 · 迎新报到服务区",
          description: `${collegeText} 集中报到 8 月 22–23 日（08:30–18:30 / 18:00）；线上已选宿舍可直接入住，未办完可现场办理。`,
          interaction: selectedCollege ? "完成学院迎新登记" : "选择学院并登记"
        };
      case 4:
        return {
          targetLoc: locationById.get("meiyuan-dorm"),
          target: locationById.get("meiyuan-dorm").position,
          title: "4/5 · 宿舍区入住体验",
          description: "了解空调四人间（3000 元/学年，水电费另计）、1.9m×0.9m 床铺与自选宿舍/现场安排提示。",
          interaction: "完成宿舍区入住打卡"
        };
      case 5:
      default:
        return {
          targetLoc: locationById.get("library"),
          target: locationById.get("library").position,
          altTarget: locationById.get("canteen-1").position,
          title: "5/5 · 图书馆 / 第一饭堂打卡",
          description: "前往图书馆或第一饭堂完成校园生活打卡，解锁可下载的 3D 合影通关纪念卡！",
          interaction: "完成校园打卡 · 生成纪念卡"
        };
    }
  }

  function advanceOnboardingTo(step) {
    onboardingStep = Math.max(1, Math.min(5, step));
    onboardingComplete = false;
    readyForChoice = false;
    updateHud();
    showChoices();
  }

  function completeOnboarding() {
    onboardingStep = 5;
    onboardingComplete = true;
    readyForChoice = false;
    updateHud();
    showChoices();
    openSouvenirCard();
  }

  function updateHud() {
    const spec = getCurrentStepSpec();
    questTitle.textContent = spec.title;
    questDetail.textContent = spec.description;
    questStepLabel.textContent = onboardingComplete ? "已完成 5 / 5 步" : `第 ${onboardingStep} / 5 步`;
    questProgressFill.style.width = `${(onboardingComplete ? 5 : onboardingStep) * 20}%`;

    if (selectedCollege) {
      questCollegeLabel.textContent = `${selectedCollege.name} · 选课批次：${selectedCollege.day} 12:00–22:00`;
    } else {
      questCollegeLabel.textContent = "尚未选择学院 · 点击右上角选择（15 个学院）";
    }

    questNavBtn.hidden = onboardingComplete || !spec.targetLoc;
    openCardBtn.hidden = !onboardingComplete;

    marker.visible = Boolean(spec.target);
    if (spec.target) marker.position.copy(spec.target);
    $("quest").dataset.stage = onboardingComplete ? "complete" : `step-${onboardingStep}`;
    labelHudDirty = true;
    refreshProximity();
  }

  function nearby() {
    if (!loaded || onboardingComplete) return false;
    const spec = getCurrentStepSpec();
    if (!spec.target) return false;
    if (player.position.distanceTo(spec.target) < 8.0) return true;
    if (spec.altTarget && player.position.distanceTo(spec.altTarget) < 8.5) return true;
    return false;
  }

  function refreshProximity() {
    const spec = getCurrentStepSpec();
    const close = nearby();
    $("interact").hidden = !close;
    $("touch-interact").hidden = !close || !mobile;
    if (close) {
      $("interact").textContent = "E · " + spec.interaction;
      $("touch-interact").textContent = spec.interaction;
    }
    const bikePrompt = $("bike-prompt");
    if (bikePrompt) {
      const nearBike = !isRidingBike && Boolean(findNearestBike());
      bikePrompt.hidden = !isRidingBike && !nearBike;
      if (isRidingBike) {
        bikePrompt.textContent = "骑行青桔单车中（2.2× 速度）· 按 F 下车";
      } else if (nearBike) {
        bikePrompt.textContent = "按 F 骑行青桔单车";
      }
    }
    let distance = spec.target ? Math.round(player.position.distanceTo(spec.target)) : 0;
    if (spec.altTarget) {
      distance = Math.min(distance, Math.round(player.position.distanceTo(spec.altTarget)));
    }
    const label = spec.target ? (close ? "已到达打卡点" : "距离目标 " + distance + " 米") : "已解锁 3D 通关纪念卡";
    if (distanceLabel.textContent !== label) distanceLabel.textContent = label;
    const location = player.position.distanceToSquared(lastLanding.position) < 35 ** 2
      ? "珠科校园 · " + lastLanding.name : "珠科校园";
    if (locationLabel.textContent !== location) locationLabel.textContent = location;
    updateNavigationProgress();
  }

  function interact() {
    if (!nearby() || dialog.open || locationsDialog.open || collegeDialog.open || cardDialog.open) return;
    triggerHeroWave(2.2);
    if (onboardingStep === 1) {
      advanceOnboardingTo(2);
      showNavNotice("已完成东门入校打卡！请前往东门地球仪核对报到材料。");
    } else if (onboardingStep === 2) {
      openKnowledge();
    } else if (onboardingStep === 3) {
      if (!selectedCollege) {
        openCollegeDialog(true);
      } else {
        advanceOnboardingTo(4);
        showNavNotice(`已完成「${selectedCollege.name}」迎新登记，请前往梅园宿舍区体验。`);
      }
    } else if (onboardingStep === 4) {
      advanceOnboardingTo(5);
      showNavNotice("已完成梅园宿舍区体验！请前往图书馆或第一饭堂打卡。");
    } else if (onboardingStep === 5) {
      completeOnboarding();
    }
  }

  function resetPlayer() {
    activeTopic = "";
    messages.replaceChildren();
    stopNavigation(false);
    movePlayerTo(CAMPUS_LOCATIONS[0]);
    onboardingStep = 1;
    onboardingComplete = false;
    readyForChoice = false;
    updateHud();
    showChoices();
    gl.domElement.focus();
  }

  let arrivalView = null;
  function movePlayerTo(destination) {
    arrivalView = destination.vista || null;
    lastLanding = destination;
    player.position.copy(destination.position);
    yaw = heading(destination.position, destination.facing);
    player.rotation.y = yaw;
    pitch = 0.30;
    fpPitch = -0.04;
    keys.clear();
    drag = null;
    updateSunShadow();
    updateLampPointLights();
    updateCamera(1);
    refreshProximity();
  }

  function teleport(destination) {
    if (!destination) return;
    const { position } = destination;
    if (!walkable(position) || bodies.some(({ mesh, box }) =>
      position.x >= box.min.x && position.x <= box.max.x &&
      position.z >= box.min.z && position.z <= box.max.z &&
      ray.intersectObject(mesh, true).length > 0)) {
      travelError.textContent = "这个地点暂时无法传送，请选择其他地点。";
      travelError.hidden = false;
      return;
    }
    stopNavigation(false);
    movePlayerTo(destination);
    if (locationsDialog.open) locationsDialog.close();
    gl.domElement.focus();
    const status = $("travel-status");
    status.textContent = "";
    requestAnimationFrame(() => { status.textContent = "已传送至" + destination.name; });
  }

  // --- Knowledge Assistant & Step 2 Verification ---
  function paragraph(parent, text, tag = "p") {
    if (!text) return;
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  }

  function message(text, kind = "answer") {
    const el = document.createElement("article");
    el.className = "message " + kind;
    paragraph(el, text);
    messages.append(el);
    return el;
  }

  function resolveActionLocation(targetId) {
    if (!targetId) return null;
    return locationByName.get(targetId) || locationById.get(targetId) || null;
  }

  function renderLocationSuggestions() {
    const nav = $("knowledge-examples");
    if (!nav) return;
    const locName = locationLabel.textContent || lastLanding?.name || "";
    const list = window.ZhuxiaokeAssistant?.getSuggestionsForLocation
      ? window.ZhuxiaokeAssistant.getSuggestionsForLocation(locName)
      : ["报到当天要带哪些材料？", "宿舍是几人间，有没有空调？", "选课系统什么时候开放？"];
    nav.replaceChildren();
    for (const qText of list) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = qText;
      btn.addEventListener("click", () => askQuestion(qText));
      nav.append(btn);
    }
  }

  function setAiModeBadge(mode) {
    lastQaMode = mode === "llm" ? "llm" : "local";
    const badge = $("ai-mode-badge");
    if (!badge) return;
    badge.dataset.mode = lastQaMode;
    badge.textContent = lastQaMode === "llm" ? "AI 大模型在线" : "本地知识库模式";
  }

  function renderAssistantActions(article, actions) {
    if (!Array.isArray(actions) || !actions.length) {
      lastQaActionCount = 0;
      return;
    }
    const valid = [];
    for (const act of actions) {
      const loc = resolveActionLocation(act?.targetId);
      if (loc && (act.type === "navigate" || act.type === "teleport")) {
        valid.push({ type: act.type, loc, label: act.label || (act.type === "navigate" ? `地面导航去${loc.name}` : `一键传送到${loc.name}`) });
      }
    }
    lastQaActionCount = valid.length;
    if (!valid.length) return;
    const box = document.createElement("div");
    box.className = "msg-actions";
    for (const act of valid) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "msg-action-btn";
      btn.dataset.action = act.type;
      btn.dataset.target = act.loc.name;
      btn.textContent = act.label;
      btn.addEventListener("click", () => {
        if (dialog.open) dialog.close();
        if (act.type === "navigate") startNavigation(act.loc);
        else teleport(act.loc);
      });
      box.append(btn);
    }
    article.append(box);
  }

  function openKnowledge() {
    keys.clear();
    if (dialog.open) return;
    $("guide").textContent = !onboardingComplete && onboardingStep === 2
      ? "第 2 步：可先询问「报到材料」，再点击下方核对卡完成确认。"
      : "输入问题，查看学校官方出处（支持大模型 RAG 与本地兜底）。";
    if (!messages.childElementCount) message("你好，我是珠小科。可以问我报到、宿舍、军训、选课、资助或校园地点导览。");
    renderLocationSuggestions();
    if (!onboardingComplete && onboardingStep === 2) readyForChoice = true;
    showChoices();
    dialog.showModal();
    $("input").focus();
  }

  let qaBusy = false;
  async function askQuestion(raw) {
    const question = raw.trim();
    if (!question || qaBusy) return;
    triggerHeroWave(2.0);
    qaBusy = true;
    message(question, "question");
    $("input").value = "";
    const thinkingEl = message("珠小科正在检索校园知识库…");
    messages.scrollTop = thinkingEl.offsetTop - messages.offsetTop - 4;

    let renderedFromLlm = false;
    try {
      const res = await fetch("../api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          currentLocation: locationLabel.textContent || "",
          selectedCollege: selectedCollege || "",
          previousTopic: activeTopic || ""
        }),
        signal: AbortSignal.timeout(12000)
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.ok && typeof data.reply === "string" && data.reply.trim()) {
          renderedFromLlm = true;
          setAiModeBadge("llm");
          thinkingEl.replaceChildren();
          paragraph(thinkingEl, data.reply.trim());
          if (Array.isArray(data.citations)) {
            for (const source of data.citations) {
              if (!source?.title || !source?.url) continue;
              const link = paragraph(thinkingEl, source.detail ? `${source.title} · ${source.detail}` : source.title, "a");
              link.href = source.url;
              link.target = "_blank";
              link.rel = "noopener";
            }
          }
          renderAssistantActions(thinkingEl, data.actions);
        }
      }
    } catch {
      // Silent fallback to local knowledge assistant
    }

    if (!renderedFromLlm) {
      setAiModeBadge("local");
      const answer = window.ZhuxiaokeAssistant.respond(question, activeTopic, {
        currentLocation: locationLabel.textContent || "",
        selectedCollege: selectedCollege || ""
      });
      activeTopic = answer.id;
      thinkingEl.replaceChildren();
      paragraph(thinkingEl, answer.summary);
      if (answer.state !== "answer") {
        const status = document.createElement("strong");
        status.textContent = answer.state === "partial" ? "部分信息待核实" : "资料范围外";
        thinkingEl.prepend(status);
      }
      if (answer.details.length) {
        const list = paragraph(thinkingEl, " ", "ul");
        for (const line of answer.details) paragraph(list, line, "li");
      }
      for (const source of answer.sources) {
        const link = paragraph(thinkingEl, source.title + " · " + source.detail, "a");
        link.href = source.url;
        link.target = "_blank";
        link.rel = "noopener";
      }
      renderAssistantActions(thinkingEl, answer.actions);
      if (!onboardingComplete && onboardingStep === 2 && answer.id === "materials" && answer.state === "answer") {
        readyForChoice = true;
        showChoices();
      }
    }

    qaBusy = false;
    messages.scrollTop = thinkingEl.offsetTop - messages.offsetTop - 4;
  }

  function showChoices() {
    const active = !onboardingComplete && onboardingStep === 2 && readyForChoice;
    choices.hidden = !active;
    choices.replaceChildren();
    if (!active) return;
    paragraph(choices, "报到材料核对卡：按 2026 级《入学须知》，报到当天必带什么？");
    const options = [
      { label: "录取通知书 + 同底版 1 寸/2 寸白底彩照各 4 张", correct: true },
      { label: "只带校园卡即可", correct: false },
      { label: "一张蓝底照片就够", correct: false }
    ];
    for (const { label, correct } of options) {
      const button = paragraph(choices, label, "button");
      button.type = "button";
      button.addEventListener("click", () => {
        if (!correct) {
          message("再核对一下官方须知：需携带录取通知书，并准备同一底版 1 寸、2 寸免冠白底彩照各 4 张。");
          messages.scrollTop = messages.scrollHeight;
          return;
        }
        dialog.close();
        advanceOnboardingTo(3);
        showNavNotice("材料核对通过！请前往迎新报到服务区查看学院选课批次。");
      });
    }
  }

  // --- 3D Souvenir Card (preserveDrawingBuffer + live 3D render + 1200x760 export) ---
  function drawRoundedRectPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  function renderSouvenirCard() {
    // Temporarily switch to a flattering front 3/4 portrait camera facing ZhuXiaoke + campus landmark behind her
    const prevRigVis = rig?.mesh?.visible;
    const prevCamPos = camera.position.clone();
    const prevCamQuat = camera.quaternion.clone();
    const prevFov = camera.fov;

    if (rig?.mesh) rig.mesh.visible = true;
    const fyaw = player.rotation.y;
    const fwdX = Math.sin(fyaw);
    const fwdZ = Math.cos(fyaw);
    const rightX = Math.cos(fyaw);
    const rightZ = -Math.sin(fyaw);

    // Front 3/4 portrait vantage: 2.35 m ahead, 0.95 m to side, 1.08 m eye height
    camera.position.set(
      player.position.x + fwdX * 2.35 + rightX * 0.95,
      player.position.y + 1.08,
      player.position.z + fwdZ * 2.35 + rightZ * 0.95
    );
    camera.fov = 44;
    camera.updateProjectionMatrix();
    camera.lookAt(player.position.x, player.position.y + 0.84, player.position.z);

    // Pose a cheerful Wave frame for the souvenir portrait if Wave animation is available
    if (rig?.mixer && rig.actions?.has("Wave")) {
      playHeroAnim("Wave", 0.01);
      rig.mixer.update(0.65);
    }
    renderFrame();

    // Restore gameplay camera & visibility immediately
    camera.position.copy(prevCamPos);
    camera.quaternion.copy(prevCamQuat);
    camera.fov = prevFov;
    camera.updateProjectionMatrix();
    if (rig?.mesh && prevRigVis !== undefined) rig.mesh.visible = prevRigVis;

    const ctx = souvenirCanvas.getContext("2d");
    const W = 1200, H = 760;

    // Background gradient
    const bgGrad = ctx.createLinearGradient(0, 0, W, H);
    bgGrad.addColorStop(0, "#0c2233");
    bgGrad.addColorStop(0.55, "#12344d");
    bgGrad.addColorStop(1, "#0d2b3b");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, W, H);

    // Subtle decorative glow & border
    const glow = ctx.createRadialGradient(220, 120, 30, 220, 120, 540);
    glow.addColorStop(0, "rgba(95, 241, 189, 0.14)");
    glow.addColorStop(1, "rgba(95, 241, 189, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);

    ctx.strokeStyle = "rgba(158, 198, 208, 0.35)";
    ctx.lineWidth = 2;
    drawRoundedRectPath(ctx, 20, 20, W - 40, H - 40, 22);
    ctx.stroke();

    // Header
    ctx.fillStyle = "#8ef3cf";
    ctx.font = "bold 17px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText("ZHUHAI COLLEGE OF SCIENCE AND TECHNOLOGY · 2026 ORIENTATION", 48, 56);

    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 32px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText("珠海科技学院 · 2026 级新生报到通关纪念卡", 48, 96);

    // 3D Live Capture Frame (left)
    const fx = 48, fy = 122, fw = 706, fh = 524;
    ctx.save();
    drawRoundedRectPath(ctx, fx, fy, fw, fh, 18);
    ctx.clip();

    const srcW = gl.domElement.width || 1;
    const srcH = gl.domElement.height || 1;
    const targetAspect = fw / fh;
    const srcAspect = srcW / srcH;
    let sx = 0, sy = 0, sw = srcW, sh = srcH;
    if (srcAspect > targetAspect) {
      sw = srcH * targetAspect;
      sx = (srcW - sw) * 0.5;
    } else {
      sh = srcW / targetAspect;
      sy = (srcH - sh) * 0.5;
    }
    ctx.drawImage(gl.domElement, sx, sy, sw, sh, fx, fy, fw, fh);

    // Subtle bottom photo caption bar
    const capGrad = ctx.createLinearGradient(0, fy + fh - 70, 0, fy + fh);
    capGrad.addColorStop(0, "rgba(9, 24, 36, 0)");
    capGrad.addColorStop(1, "rgba(9, 24, 36, 0.84)");
    ctx.fillStyle = capGrad;
    ctx.fillRect(fx, fy + fh - 70, fw, 70);
    ctx.fillStyle = "#dff7f0";
    ctx.font = "bold 17px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText(`3D 实时合影 · ${locationLabel.textContent || "珠科校园"} · ${TOD_PRESETS[currentTod].label}`, fx + 20, fy + fh - 22);
    ctx.restore();

    ctx.strokeStyle = "rgba(124, 255, 223, 0.55)";
    ctx.lineWidth = 2.5;
    drawRoundedRectPath(ctx, fx, fy, fw, fh, 18);
    ctx.stroke();

    // Right info card
    const rx = 778, ry = 122, rw = 374, rh = 524;
    ctx.fillStyle = "rgba(13, 39, 57, 0.88)";
    drawRoundedRectPath(ctx, rx, ry, rw, rh, 18);
    ctx.fill();
    ctx.strokeStyle = "rgba(158, 198, 208, 0.35)";
    ctx.lineWidth = 1.5;
    drawRoundedRectPath(ctx, rx, ry, rw, rh, 18);
    ctx.stroke();

    // College badge
    ctx.fillStyle = "#b8eed4";
    drawRoundedRectPath(ctx, rx + 22, ry + 24, 132, 28, 14);
    ctx.fill();
    ctx.fillStyle = "#12344a";
    ctx.font = "bold 14px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText("2026 级新生档案", rx + 36, ry + 43);

    const collegeTitle = selectedCollege ? selectedCollege.name : "珠海科技学院 2026 级新生";
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 24px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText(collegeTitle, rx + 22, ry + 84, rw - 44);

    // Official facts box
    ctx.fillStyle = "rgba(255, 255, 255, 0.06)";
    drawRoundedRectPath(ctx, rx + 22, ry + 104, rw - 44, 144, 12);
    ctx.fill();

    const batchLine = selectedCollege
      ? `正式选课：${selectedCollege.day} 12:00–22:00`
      : "正式选课：8 月 24 日 / 25 日分批";
    const infoLines = [
      batchLine,
      "选课预选：8 月 22 日 15:00 开放",
      "集中报到：8 月 22 日至 23 日",
      "新生宿舍：空调四人间 · 3000 元/学年"
    ];
    ctx.fillStyle = "#d9eef6";
    ctx.font = "16px 'Microsoft YaHei','PingFang SC',sans-serif";
    for (let i = 0; i < infoLines.length; i++) {
      ctx.fillText(infoLines[i], rx + 36, ry + 134 + i * 31, rw - 72);
    }

    // 5 Onboarding Badges
    ctx.fillStyle = "#8ef3cf";
    ctx.font = "bold 17px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText("报到第一天 · 5 步通关徽章", rx + 22, ry + 282);

    const badges = [
      "✓ 01 东门入校迎新（安基东路 8 号）",
      "✓ 02 地球仪核对通知书与白底照",
      "✓ 03 迎新服务区确认学院选课日",
      "✓ 04 梅园宿舍区入住标准体验",
      "✓ 05 图书馆 / 第一饭堂校园打卡"
    ];
    for (let i = 0; i < badges.length; i++) {
      const by = ry + 302 + i * 41;
      ctx.fillStyle = "rgba(95, 241, 189, 0.14)";
      drawRoundedRectPath(ctx, rx + 22, by, rw - 44, 32, 8);
      ctx.fill();
      ctx.strokeStyle = "rgba(95, 241, 189, 0.45)";
      ctx.lineWidth = 1;
      drawRoundedRectPath(ctx, rx + 22, by, rw - 44, 32, 8);
      ctx.stroke();
      ctx.fillStyle = "#ebfff7";
      ctx.font = "bold 15px 'Microsoft YaHei','PingFang SC',sans-serif";
      ctx.fillText(badges[i], rx + 34, by + 21, rw - 68);
    }

    // Footer Motto & Address
    ctx.fillStyle = "#ffe0a8";
    ctx.font = "bold 24px 'Microsoft YaHei','PingFang SC',sans-serif";
    ctx.fillText("校训：爱国 · 勤奋 · 和谐 · 创新", 48, 706);

    ctx.fillStyle = "#b5d2e0";
    ctx.font = "16px 'Microsoft YaHei','PingFang SC',sans-serif";
    const dateStr = new Date().toLocaleDateString("zh-CN");
    const rightFoot = `珠小科迎新导览留念 · ${dateStr}`;
    const textW = ctx.measureText(rightFoot).width;
    ctx.fillText(rightFoot, W - 48 - textW, 704);

    try {
      downloadCardLink.href = souvenirCanvas.toDataURL("image/png");
    } catch {
      downloadCardLink.removeAttribute("href");
    }
  }

  function openSouvenirCard() {
    keys.clear();
    renderSouvenirCard();
    if (!cardDialog.open) cardDialog.showModal();
  }

  // --- Map Coordinate Helpers & Minimap / Full-Screen Interactive Map ---
  function parseMinimapMeta(meta) {
    if (!meta || typeof meta !== "object") return null;
    const b = meta.bounds || meta.worldBounds || meta;
    if (Array.isArray(b) && b.length >= 4) {
      return { minX: Number(b[0]), minZ: Number(b[1]), maxX: Number(b[2]), maxZ: Number(b[3]) };
    }
    const minX = b.minX ?? b.min_x ?? b.worldMinX;
    const maxX = b.maxX ?? b.max_x ?? b.worldMaxX;
    const minZ = b.minZ ?? b.min_z ?? b.worldMinZ;
    const maxZ = b.maxZ ?? b.max_z ?? b.worldMaxZ;
    if ([minX, maxX, minZ, maxZ].every(v => typeof v === "number" && Number.isFinite(v)) && maxX > minX && maxZ > minZ) {
      return { minX, maxX, minZ, maxZ };
    }
    return null;
  }

  function loadMinimapAssets() {
    minimapState.ready = true;
    fetch("./assets/campus-minimap.json", { cache: "no-store" })
      .then(r => (r.ok ? r.json() : null))
      .then(meta => {
        const parsed = parseMinimapMeta(meta);
        if (parsed) minimapState.bounds = parsed;
        drawMinimap();
        if (locationsDialog.open) drawFullmap();
      })
      .catch(() => {});

    const img = new Image();
    img.onload = () => {
      minimapState.image = img;
      minimapState.imageLoaded = true;
      drawMinimap();
      if (locationsDialog.open) drawFullmap();
    };
    img.onerror = () => {
      minimapState.imageLoaded = false;
    };
    img.src = "./assets/campus-minimap.webp";
  }

  function drawMapBase(ctx, width, height, viewCenterX, viewCenterZ, pxPerMeter) {
    ctx.fillStyle = "#0e2536";
    ctx.fillRect(0, 0, width, height);

    const toScreenX = wx => width * 0.5 + (wx - viewCenterX) * pxPerMeter;
    const toScreenY = wz => height * 0.5 + (wz - viewCenterZ) * pxPerMeter;

    // Minimap baked image when available
    if (minimapState.imageLoaded && minimapState.image) {
      const b = minimapState.bounds;
      const sx = toScreenX(b.minX);
      const sy = toScreenY(b.minZ);
      const sw = (b.maxX - b.minX) * pxPerMeter;
      const sh = (b.maxZ - b.minZ) * pxPerMeter;
      ctx.drawImage(minimapState.image, sx, sy, sw, sh);
    } else {
      // Safe fallback campus grid + road graph network
      const step = pxPerMeter < 0.25 ? 200 : 100;
      const halfWm = (width * 0.5) / pxPerMeter;
      const halfHm = (height * 0.5) / pxPerMeter;
      const startX = Math.floor((viewCenterX - halfWm) / step) * step;
      const endX = viewCenterX + halfWm;
      const startZ = Math.floor((viewCenterZ - halfHm) / step) * step;
      const endZ = viewCenterZ + halfHm;

      ctx.strokeStyle = "rgba(158, 198, 208, 0.11)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let gx = startX; gx <= endX; gx += step) {
        const px = toScreenX(gx);
        ctx.moveTo(px, 0);
        ctx.lineTo(px, height);
      }
      for (let gz = startZ; gz <= endZ; gz += step) {
        const py = toScreenY(gz);
        ctx.moveTo(0, py);
        ctx.lineTo(width, py);
      }
      ctx.stroke();

      // Water bounds hint
      if (water.length) {
        ctx.fillStyle = "rgba(33, 108, 126, 0.42)";
        for (let i = 0; i < water.length; i++) {
          const wb = water[i].box;
          const rx = toScreenX(wb.min.x);
          const ry = toScreenY(wb.min.z);
          ctx.fillRect(rx, ry, (wb.max.x - wb.min.x) * pxPerMeter, (wb.max.z - wb.min.z) * pxPerMeter);
        }
      }
    }

    // Road graph overlay (always crisp)
    if (navGraph?.edges?.length) {
      ctx.strokeStyle = minimapState.imageLoaded ? "rgba(195, 232, 245, 0.24)" : "rgba(165, 214, 228, 0.42)";
      ctx.lineWidth = Math.max(1, Math.min(2.6, pxPerMeter * 4.2));
      ctx.beginPath();
      for (let i = 0; i < navGraph.edges.length; i++) {
        const e = navGraph.edges[i];
        if (e.kind === "plaza_connector") continue;
        const a = navGraph.nodesById.get(e.from);
        const b = navGraph.nodesById.get(e.to);
        if (!a || !b) continue;
        ctx.moveTo(toScreenX(a.x), toScreenY(a.z));
        ctx.lineTo(toScreenX(b.x), toScreenY(b.z));
      }
      ctx.stroke();
    }

    // Active A* navigation path
    if (navState.active && navState.points.length >= 2) {
      ctx.save();
      ctx.strokeStyle = "#38f2c8";
      ctx.lineWidth = Math.max(2.5, Math.min(5, pxPerMeter * 6));
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      ctx.shadowColor = "rgba(56, 242, 200, 0.65)";
      ctx.shadowBlur = 6;
      ctx.beginPath();
      ctx.moveTo(toScreenX(navState.points[0].x), toScreenY(navState.points[0].z));
      for (let i = 1; i < navState.points.length; i++) {
        ctx.lineTo(toScreenX(navState.points[i].x), toScreenY(navState.points[i].z));
      }
      ctx.stroke();
      ctx.restore();
    }

    return { toScreenX, toScreenY };
  }

  function drawPlayerArrow(ctx, px, py, size = 7) {
    // yaw = 0 faces +Z (down on map), yaw = +PI/2 faces +X (right on map)
    // Screen heading vector: (sin(yaw), cos(yaw))
    const ang = Math.atan2(Math.cos(yaw), Math.sin(yaw));
    ctx.save();
    ctx.translate(px, py);
    ctx.rotate(ang);
    ctx.fillStyle = "#ffd166";
    ctx.strokeStyle = "#112b3d";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(size * 1.45, 0);
    ctx.lineTo(-size * 0.9, -size * 0.85);
    ctx.lineTo(-size * 0.45, 0);
    ctx.lineTo(-size * 0.9, size * 0.85);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawMinimap() {
    if (minimapState.collapsed) return;
    const cssSize = mobile ? 136 : 200;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const targetPx = Math.round(cssSize * dpr);
    if (minimapCanvas.width !== targetPx || minimapCanvas.height !== targetPx) {
      minimapCanvas.width = targetPx;
      minimapCanvas.height = targetPx;
    }

    const ctx = minimapCanvas.getContext("2d");
    ctx.save();
    ctx.scale(dpr, dpr);

    const b = minimapState.bounds;
    let cx, cz, ppm;
    if (minimapState.zoomMode === "overview") {
      cx = (b.minX + b.maxX) * 0.5;
      cz = (b.minZ + b.maxZ) * 0.5;
      const span = Math.max(b.maxX - b.minX, b.maxZ - b.minZ);
      ppm = (cssSize - 16) / span;
    } else {
      cx = player.position.x;
      cz = player.position.z;
      ppm = cssSize / 420; // ~420m across minimap
    }

    const { toScreenX, toScreenY } = drawMapBase(ctx, cssSize, cssSize, cx, cz, ppm);
    const spec = getCurrentStepSpec();

    // Landmarks
    for (let i = 0; i < CAMPUS_LOCATIONS.length; i++) {
      const loc = CAMPUS_LOCATIONS[i];
      const lx = toScreenX(loc.anchor.x);
      const ly = toScreenY(loc.anchor.z);
      if (lx < -10 || lx > cssSize + 10 || ly < -10 || ly > cssSize + 10) continue;
      const isQuest = spec.targetLoc?.id === loc.id;
      ctx.fillStyle = isQuest ? "#5ff1bd" : "#d6effa";
      ctx.beginPath();
      ctx.arc(lx, ly, isQuest ? 4.2 : 2.6, 0, Math.PI * 2);
      ctx.fill();
      if (isQuest) {
        ctx.strokeStyle = "rgba(95, 241, 189, 0.7)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(lx, ly, 7 + Math.sin(time * 4) * 1.5, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    // Player arrow
    drawPlayerArrow(ctx, toScreenX(player.position.x), toScreenY(player.position.z), 6.5);
    ctx.restore();
  }

  function setMinimapCollapsed(collapsed) {
    minimapState.collapsed = collapsed;
    minimapBody.hidden = collapsed;
    minimapWidget.classList.toggle("is-collapsed", collapsed);
    minimapZoomBtn.hidden = collapsed;
    minimapCollapseBtn.textContent = collapsed ? "展开" : "收起";
    minimapCollapseBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
    labelHudDirty = true;
    if (!collapsed) drawMinimap();
  }

  function drawFullmap() {
    if (!locationsDialog.open) return;
    const rect = fullmapCanvas.getBoundingClientRect();
    const w = Math.max(240, Math.round(rect.width || 600));
    const h = Math.max(220, Math.round(rect.height || 520));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (fullmapCanvas.width !== Math.round(w * dpr) || fullmapCanvas.height !== Math.round(h * dpr)) {
      fullmapCanvas.width = Math.round(w * dpr);
      fullmapCanvas.height = Math.round(h * dpr);
    }

    const ctx = fullmapCanvas.getContext("2d");
    ctx.save();
    ctx.scale(dpr, dpr);

    const { toScreenX, toScreenY } = drawMapBase(ctx, w, h, fullmapState.centerX, fullmapState.centerZ, fullmapState.scale);
    const spec = getCurrentStepSpec();
    fullmapState.pinScreenPositions = [];

    ctx.font = "bold 12px 'Microsoft YaHei','PingFang SC',sans-serif";
    const placedLabels = [];
    const overlapsAny = (x, y, bw, bh) => {
      for (let j = 0; j < placedLabels.length; j++) {
        const b = placedLabels[j];
        if (x < b.x + b.w + 4 && x + bw + 4 > b.x && y < b.y + b.h + 3 && y + bh + 3 > b.y) {
          return true;
        }
      }
      return false;
    };

    for (let i = 0; i < CAMPUS_LOCATIONS.length; i++) {
      const loc = CAMPUS_LOCATIONS[i];
      const sx = toScreenX(loc.anchor.x);
      const sy = toScreenY(loc.anchor.z);
      fullmapState.pinScreenPositions.push({ id: loc.id, x: sx, y: sy });
      if (sx < -40 || sx > w + 40 || sy < -30 || sy > h + 30) continue;

      const isSelected = fullmapState.selectedId === loc.id;
      const isQuest = spec.targetLoc?.id === loc.id;

      if (isQuest) {
        ctx.strokeStyle = "rgba(95, 241, 189, 0.75)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(sx, sy, 10, 0, Math.PI * 2);
        ctx.stroke();
      }

      ctx.fillStyle = isSelected ? "#ffcf66" : (isQuest ? "#5ff1bd" : "#ffffff");
      ctx.strokeStyle = "#102a3c";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(sx, sy, isSelected ? 7.5 : 5.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Pin label with automatic de-collision (prevents 东门 / 迎新报到服务区 overlap)
      const tw = ctx.measureText(loc.name).width;
      const bw = tw + 12;
      const bh = 18;
      const candidates = loc.id === "welcome_zone"
        ? [
            [sx - bw * 0.5, sy + 11],
            [sx - bw - 10, sy - 9],
            [sx - bw * 0.5, sy - 26],
            [sx + 10, sy - 9]
          ]
        : [
            [sx - bw * 0.5, sy - 24],
            [sx - bw * 0.5, sy + 11],
            [sx + 10, sy - 9],
            [sx - bw - 10, sy - 9],
            [sx - bw * 0.5, sy - 44],
            [sx - bw * 0.5, sy + 30]
          ];
      let lx = candidates[0][0];
      let ly = candidates[0][1];
      for (let cIdx = 0; cIdx < candidates.length; cIdx++) {
        const [cx, cy] = candidates[cIdx];
        if (!overlapsAny(cx, cy, bw, bh)) {
          lx = cx;
          ly = cy;
          break;
        }
      }
      placedLabels.push({ x: lx, y: ly, w: bw, h: bh });
      if (Math.hypot(lx + bw * 0.5 - sx, ly + bh * 0.5 - sy) > 22) {
        ctx.strokeStyle = "rgba(238, 248, 252, 0.55)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.lineTo(lx + bw * 0.5, ly + bh * 0.5);
        ctx.stroke();
      }
      ctx.fillStyle = isSelected ? "rgba(255, 207, 102, 0.94)" : "rgba(15, 42, 60, 0.84)";
      drawRoundedRectPath(ctx, lx, ly, bw, bh, 6);
      ctx.fill();
      ctx.fillStyle = isSelected ? "#102838" : "#eef8fc";
      ctx.fillText(loc.name, lx + 6, ly + 13);
    }

    drawPlayerArrow(ctx, toScreenX(player.position.x), toScreenY(player.position.z), 8);
    ctx.restore();
  }

  function resetFullmapView() {
    const b = minimapState.bounds;
    const rect = fullmapCanvas.getBoundingClientRect();
    const w = rect.width || 600;
    const h = rect.height || 520;
    fullmapState.centerX = (b.minX + b.maxX) * 0.5;
    fullmapState.centerZ = (b.minZ + b.maxZ) * 0.5;
    fullmapState.scale = Math.max(0.14, Math.min(w / (b.maxX - b.minX), h / (b.maxZ - b.minZ)) * 0.95);
    drawFullmap();
  }

  function renderLocationDetailCard(loc) {
    if (!loc) {
      locationDetailCard.hidden = true;
      return;
    }
    locationDetailCard.hidden = false;
    locationDetailCard.replaceChildren();
    const dist = Math.round(player.position.distanceTo(loc.position));

    const head = document.createElement("div");
    head.className = "detail-head";
    const titleWrap = document.createElement("div");
    titleWrap.className = "detail-title-wrap";
    const h3 = document.createElement("h3");
    h3.textContent = loc.name;
    const badge = document.createElement("span");
    badge.className = "detail-badge";
    badge.textContent = loc.category;
    titleWrap.append(h3, badge);

    const distEl = document.createElement("span");
    distEl.className = "detail-dist";
    distEl.textContent = `距离 ${dist} 米`;
    head.append(titleWrap, distEl);

    const summary = document.createElement("p");
    summary.className = "detail-summary";
    summary.textContent = loc.summary;

    const note = document.createElement("p");
    note.className = "detail-note";
    note.textContent = `提示：${loc.note}`;

    const actions = document.createElement("div");
    actions.className = "detail-actions";
    const navBtn = document.createElement("button");
    navBtn.type = "button";
    navBtn.className = "detail-nav";
    navBtn.textContent = "路线导航";
    navBtn.addEventListener("click", () => startNavigation(loc));

    const tpBtn = document.createElement("button");
    tpBtn.type = "button";
    tpBtn.className = "detail-tp";
    tpBtn.textContent = "一键传送";
    tpBtn.addEventListener("click", () => teleport(loc));
    actions.append(navBtn, tpBtn);

    locationDetailCard.append(head, summary, note, actions);
  }

  function selectFullmapLocation(loc, panToIt = false) {
    if (!loc) return;
    fullmapState.selectedId = loc.id;
    if (panToIt) {
      fullmapState.centerX = loc.anchor.x;
      fullmapState.centerZ = loc.anchor.z;
      fullmapState.scale = Math.max(fullmapState.scale, 0.55);
    }
    renderLocationDetailCard(loc);
    renderDestinationList();
    drawFullmap();
  }

  function renderMapCategories() {
    mapCategoriesEl.replaceChildren();
    for (const cat of MAP_CATEGORIES) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = cat;
      btn.setAttribute("aria-selected", fullmapState.category === cat ? "true" : "false");
      btn.addEventListener("click", () => {
        fullmapState.category = cat;
        renderMapCategories();
        renderDestinationList();
      });
      mapCategoriesEl.append(btn);
    }
  }

  function renderDestinationList() {
    destinationListEl.replaceChildren();
    const q = fullmapState.search.trim().toLowerCase();
    const filtered = CAMPUS_LOCATIONS.filter(loc => {
      if (fullmapState.category !== "全部" && loc.category !== fullmapState.category) return false;
      if (!q) return true;
      return loc.name.toLowerCase().includes(q)
        || loc.category.toLowerCase().includes(q)
        || loc.summary.toLowerCase().includes(q)
        || loc.keywords.some(k => k.toLowerCase().includes(q));
    });

    if (!filtered.length) {
      const empty = document.createElement("p");
      empty.className = "detail-note";
      empty.textContent = "未找到匹配的校园地标，请更换关键词或分类筛选。";
      destinationListEl.append(empty);
      return;
    }

    for (const destination of filtered) {
      const item = document.createElement("div");
      item.className = "destination-item";
      if (fullmapState.selectedId === destination.id) item.classList.add("is-selected");
      item.addEventListener("click", () => selectFullmapLocation(destination, true));

      const meta = document.createElement("div");
      meta.className = "destination-meta";
      const label = document.createElement("span");
      label.className = "destination-name";
      label.textContent = destination.name;
      const sub = document.createElement("span");
      sub.className = "destination-sub";
      sub.textContent = `${destination.category} · ${Math.round(player.position.distanceTo(destination.position))} 米`;
      meta.append(label, sub);

      const btns = document.createElement("div");
      btns.className = "destination-btns";

      const tpBtn = document.createElement("button");
      tpBtn.type = "button";
      tpBtn.className = "dest-teleport";
      tpBtn.textContent = "传送";
      tpBtn.setAttribute("aria-label", `传送至${destination.name}`);
      tpBtn.addEventListener("click", ev => { ev.stopPropagation(); teleport(destination); });

      const navBtn = document.createElement("button");
      navBtn.type = "button";
      navBtn.className = "dest-nav";
      navBtn.textContent = "导航";
      navBtn.setAttribute("aria-label", `导航前往${destination.name}`);
      navBtn.addEventListener("click", ev => { ev.stopPropagation(); startNavigation(destination); });

      btns.append(tpBtn, navBtn);
      item.append(meta, btns);
      destinationListEl.append(item);
    }
  }

  function openLocations() {
    if (!loaded || locationsDialog.open || dialog.open || collegeDialog.open || cardDialog.open) return;
    keys.clear();
    travelError.hidden = true;
    const spec = getCurrentStepSpec();
    const hasQuestTarget = Boolean(spec.targetLoc);
    questTravelButton.hidden = !hasQuestTarget;
    navQuestButton.hidden = !hasQuestTarget;
    if (spec.targetLoc) fullmapState.selectedId = spec.targetLoc.id;
    renderMapCategories();
    renderDestinationList();
    renderLocationDetailCard(locationById.get(fullmapState.selectedId) || CAMPUS_LOCATIONS[0]);
    locationsDialog.showModal();
    requestAnimationFrame(() => resetFullmapView());
  }

  // --- Anti-Overlap Toggleable 3D Building Floating Labels ---
  function initLabelsLayer() {
    labelsLayer.replaceChildren();
    labelEntries.length = 0;
    for (const loc of CAMPUS_LOCATIONS) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "label-pill";
      btn.hidden = true;
      const nameSpan = document.createElement("span");
      nameSpan.textContent = loc.name;
      const distSpan = document.createElement("span");
      distSpan.className = "label-dist";
      btn.append(nameSpan, distSpan);
      btn.addEventListener("click", () => startNavigation(loc));
      labelsLayer.append(btn);
      labelEntries.push({
        loc,
        el: btn,
        distEl: distSpan,
        lastDist: -1,
        estWidth: loc.name.length * 13 + 64,
        estHeight: 28
      });
    }
  }

  function setLabelsEnabled(enabled) {
    labelsEnabled = Boolean(enabled);
    toggleLabelsButton.setAttribute("aria-pressed", labelsEnabled ? "true" : "false");
    labelsLayer.hidden = !labelsEnabled;
    if (!labelsEnabled) {
      visibleLabelCount = 0;
      for (const item of labelEntries) item.el.hidden = true;
    }
  }

  function refreshHudSafeRects() {
    const rects = [];
    const ids = ["quest", "minimap-widget", "touch-move"];
    for (const id of ids) {
      const el = $(id);
      if (!el || el.hidden) continue;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) rects.push({ l: r.left - 8, t: r.top - 8, r: r.right + 8, b: r.bottom + 8 });
    }
    for (const sel of [".menu", ".bottom", "footer"]) {
      const el = document.querySelector(sel);
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) rects.push({ l: r.left - 8, t: r.top - 8, r: r.right + 8, b: r.bottom + 8 });
    }
    hudSafeRects = rects;
    labelHudDirty = false;
  }

  function rectsOverlap(a, b) {
    return a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;
  }

  function updateFloatingLabels() {
    if (!loaded || !labelsEnabled || dialog.open || locationsDialog.open || collegeDialog.open || cardDialog.open) {
      visibleLabelCount = 0;
      for (let i = 0; i < labelEntries.length; i++) {
        if (!labelEntries[i].el.hidden) labelEntries[i].el.hidden = true;
      }
      return;
    }

    const w = viewport.clientWidth;
    const h = viewport.clientHeight;
    if (!w || !h) return;

    if (labelHudDirty || (labelFrameTick++ % 20 === 0)) {
      refreshHudSafeRects();
    }

    const spec = getCurrentStepSpec();
    const candidates = [];
    for (let i = 0; i < labelEntries.length; i++) {
      const entry = labelEntries[i];
      const { loc } = entry;
      _projVec.set(loc.anchor.x, loc.labelHeight, loc.anchor.z);
      const dist = camera.position.distanceTo(_projVec);
      const isNavGoal = navState.active && navState.name === loc.name;
      const isQuest = isNavGoal || spec.targetLoc?.id === loc.id;
      // Regular landmarks only appear within 220 m (smoothly fading out across 150–220 m); active nav/quest target stays visible at any distance.
      if (!isNavGoal && dist >= 220) {
        entry.el.hidden = true;
        continue;
      }
      _projVec.project(camera);
      if (_projVec.z < -1 || _projVec.z > 1) {
        entry.el.hidden = true;
        continue;
      }
      const sx = (_projVec.x * 0.5 + 0.5) * w;
      const sy = (-_projVec.y * 0.5 + 0.5) * h;
      if (sx < 30 || sx > w - 30 || sy < 24 || sy > h - 24) {
        entry.el.hidden = true;
        continue;
      }

      const opacity = isNavGoal ? 1 : (dist <= 150 ? 1 : Math.max(0.08, 1 - (dist - 150) / 70));
      candidates.push({
        entry,
        sx,
        sy,
        dist,
        opacity,
        isNavGoal,
        isQuest,
        score: (isNavGoal ? -20000 : isQuest ? -10000 : 0) + dist - loc.priority * 3
      });
    }

    candidates.sort((a, b) => a.score - b.score);

    // Avoid covering the center-screen avatar & main building facade signage for regular labels
    const centerKeepout = { l: w * 0.42, t: h * 0.44, r: w * 0.58, b: h * 0.80 };
    const occupied = hudSafeRects.slice();
    let shown = 0;
    const maxLabels = 7;
    for (let i = 0; i < candidates.length; i++) {
      const c = candidates[i];
      const { entry, sx, sy, dist, opacity, isNavGoal, isQuest } = c;
      const halfW = entry.estWidth * 0.5;
      const halfH = entry.estHeight * 0.5;
      const rect = {
        l: sx - halfW - 4,
        t: sy - halfH - 4,
        r: sx + halfW + 4,
        b: sy + halfH + 4
      };

      const hitsCenter = !isNavGoal && rectsOverlap(rect, centerKeepout);
      const limitHit = !isNavGoal && shown >= maxLabels;
      if (limitHit || hitsCenter || occupied.some(o => rectsOverlap(rect, o))) {
        entry.el.hidden = true;
        continue;
      }

      occupied.push(rect);
      shown++;
      entry.el.hidden = false;
      entry.el.style.opacity = opacity.toFixed(2);
      entry.el.classList.toggle("is-quest", isQuest);
      const dRounded = Math.round(dist);
      if (entry.lastDist !== dRounded) {
        entry.lastDist = dRounded;
        entry.distEl.textContent = `${dRounded} 米`;
      }
      entry.el.style.transform = `translate3d(${Math.round(sx - halfW)}px, ${Math.round(sy - halfH)}px, 0)`;
    }
    visibleLabelCount = shown;
  }

  // --- Collision & Movement ---
  function walkable(location) {
    origin.set(location.x, 60, location.z);
    ray.set(origin, down);
    ray.far = 63;
    return ray.intersectObject(floor, false).length > 0 &&
      !water.some(({ mesh, box }) => location.x >= box.min.x && location.x <= box.max.x && location.z >= box.min.z && location.z <= box.max.z && ray.intersectObject(mesh, false).length > 0);
  }

  // The four corner flights have the same 13 + 13 rises as the model.
  // Never snap across a parapet, jump between runs or step into the water.
  function poolSurface(x,z) {
    const west=x < -662.4, north=z < 909.6;
    const d=west ? -701.6-x : x+623.2;
    const t=north ? z-879.4 : 939.8-z;
    if(d<=0 && t>=0) {
      if((d>-.48 && t>1.3) || (t<.44 && d<-.01)) return null;
      if(z>883.32 && z<934.08 && (Math.abs(x+681.2)<12.93 || Math.abs(x+645.8)<12.93)) return null;
      return 4.3;
    }
    if(d<0 || d>3.49 || t<0 || t>=6.36) return 0;
    if(t<.92) return d<1.92 ? 4.3 : 0;
    if(t>=5.08) return 2.15;
    const rise=Math.min(13,Math.floor((t-.92)/.32)+1)*4.3/26;
    return d>=1.92 ? rise : 4.3-rise+4.3/26;
  }

  function clearStep(from, to) {
    direction.copy(to).sub(from);
    const distance = direction.length();
    if (distance < 0.001 || !walkable(to)) return false;
    if(to.x>-708 && to.x<-617 && to.z>873 && to.z<946) {
      const h=poolSurface(to.x,to.z);
      if(h===null || Math.abs(h+.27-from.y)>.43) return false;
      if(h>0 || from.y>.3) {
        to.y=h+.27;
        return true;
      }
    }
    direction.multiplyScalar(1 / distance);
    bbox.setFromPoints([from, to]);
    bbox.expandByScalar(0.58);
    const close = bodies.filter(o => o.box.intersectsBox(bbox));
    ray.far = distance + 0.48;
    for (const side of [0, -0.36, 0.36]) {
      origin.set(from.x - direction.z * side, 1.1, from.z + direction.x * side);
      ray.set(origin, direction);
      if (close.some(o => ray.intersectObject(o.mesh, true).length > 0)) return false;
    }
    if (Math.hypot(to.x - GLOBE_CENTER.x, to.z - GLOBE_CENTER.z) < 3.6) return false;
    return true;
  }

  function walk(dt) {
    const vertical = Number(keys.has("KeyW") || keys.has("ArrowUp")) - Number(keys.has("KeyS") || keys.has("ArrowDown"));
    const lateral = Number(keys.has("KeyD") || keys.has("ArrowRight")) - Number(keys.has("KeyA") || keys.has("ArrowLeft"));
    const running = keys.has("ShiftLeft") || keys.has("ShiftRight");
    const baseSpeed = running ? 10.2 : 6.1;
    const amount = dt * (isRidingBike ? 6.1 * 2.2 : baseSpeed);
    desired.set(Math.sin(yaw) * vertical - Math.cos(yaw) * lateral, 0, Math.cos(yaw) * vertical + Math.sin(yaw) * lateral).normalize().multiplyScalar(amount);
    const p = player.position;
    previous.copy(p);
    if (desired.lengthSq() > 0) {
      probe.copy(p).add(desired);
      if (clearStep(p, probe)) p.copy(probe);
      else {
        probe.set(p.x + desired.x, p.y, p.z);
        if (clearStep(p, probe)) p.copy(probe);
        probe.set(p.x, p.y, p.z + desired.z);
        if (clearStep(p, probe)) p.copy(probe);
      }
    }
    const moving = p.distanceToSquared(previous) > 1e-7;
    if (moving) {
      const angle = heading(previous, p);
      const difference = Math.atan2(Math.sin(angle - player.rotation.y), Math.cos(angle - player.rotation.y));
      player.rotation.y += difference * Math.min(1, dt * 14);
      walkPhase += dt * (isRidingBike ? 16 : (running ? 15 : 10.5));
      waveUntil = 0;
    }
    if (rig?.mixer && rig.actions?.size) {
      if (isRidingBike) {
        playHeroAnim("Idle", 0.16);
        rig.mesh.position.set(0, 0.34 + (moving ? Math.abs(Math.sin(walkPhase)) * 0.02 : 0), -0.22);
        rig.mesh.rotation.x = 0.14;
      } else {
        rig.mesh.position.set(0, 0, 0);
        rig.mesh.rotation.x = 0;
        if (moving) playHeroAnim(running ? "Run" : "Walk", 0.16);
        else if (time < waveUntil && rig.actions.has("Wave")) playHeroAnim("Wave", 0.20);
        else playHeroAnim("Idle", 0.24);
      }
    } else if (rig?.limbs?.size === 4) {
      const swing = moving ? Math.sin(walkPhase) * 0.57 : 0;
      const smooth = Math.min(1, dt * 13);
      for (const [name, motion] of [["Leg_L", swing], ["Leg_R", -swing], ["Arm_L", -swing * 0.66], ["Arm_R", swing * 0.66]]) {
        const limb = rig.limbs.get(name);
        limb.rotation.x = THREE.MathUtils.lerp(limb.rotation.x, motion, smooth);
      }
      rig.mesh.position.y = moving ? Math.abs(Math.sin(walkPhase)) * 0.075 : Math.sin(time * 3.3) * 0.014;
    }
    if (moving) {
      updateSunShadow();
      updateLampPointLights();
    }
  }

  function updateCamera(alpha) {
    if (arrivalView) {
      if (drag || keys.size || navState.active || cinema.active || cameraMode === "first") {
        arrivalView = null;
      } else {
        camera.position.set(...arrivalView[0]);
        camera.lookAt(...arrivalView[1]);
        cameraPosition.copy(camera.position);
        return;
      }
    }
    if (cameraMode === "first") {
      aim.set(player.position.x, player.position.y + 1.65, player.position.z);
      const cosP = Math.cos(fpPitch);
      direction.set(Math.sin(yaw) * cosP, Math.sin(fpPitch), Math.cos(yaw) * cosP);
      if (alpha >= 0.999) cameraPosition.copy(aim);
      else cameraPosition.lerp(aim, Math.min(1, alpha * 2.2));
      camera.position.copy(cameraPosition);
      cameraGoal.copy(cameraPosition).add(direction);
      camera.lookAt(cameraGoal);
      return;
    }

    const anglePitch = Math.cos(pitch) * cameraDistance;
    aim.set(player.position.x, player.position.y + 1.28, player.position.z);
    cameraGoal.set(aim.x - Math.sin(yaw) * anglePitch, aim.y + Math.sin(pitch) * cameraDistance, aim.z - Math.cos(yaw) * anglePitch);
    direction.copy(cameraGoal).sub(aim);
    const length = direction.length();
    direction.divideScalar(length);
    ray.set(aim, direction);
    ray.far = length;
    let closest = length;
    bbox.setFromPoints([aim, cameraGoal]);
    for (const entry of bodies) {
      if (!entry.box.intersectsBox(bbox)) continue;
      const hits = ray.intersectObject(entry.mesh, true);
      if (hits.length) closest = Math.min(closest, Math.max(1.25, hits[0].distance - 0.28));
    }
    if (closest < length) cameraGoal.copy(aim).addScaledVector(direction, closest);
    cameraPosition.lerp(cameraGoal, alpha);
    camera.position.copy(cameraPosition);
    camera.lookAt(aim);
  }

  function resize() {
    const { clientWidth: w, clientHeight: h } = viewport;
    if (!w || !h) return;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    gl.setSize(w, h, false);
    const pr = gl.getPixelRatio();
    composer.setPixelRatio(pr);
    composer.setSize(w, h);
    gtaoPass.setSize(Math.max(1, Math.round(w * pr * 0.38)), Math.max(1, Math.round(h * pr * 0.38)));
    bloomPass.setSize(Math.max(1, Math.round(w * pr * 0.28)), Math.max(1, Math.round(h * pr * 0.28)));
    labelHudDirty = true;
    if (locationsDialog.open) drawFullmap();
  }

  // --- Input & UI Events ---
  // Each take is a short dolly on its own side of the buildings. Cut under a
  // short fade rather than interpolating through campus geometry between sites.
  const takes = [
    ["东门广场", [318, 7.2, 627], [309, 4.4, 611], [286, 4.6, 600], 46],
    ["风荷湖与图书馆", [408, 20, 221], [369, 10, 182], [244, 13, 118], 48],
    ["明德楼与致远湖", [-161, 13, 396], [-125, 8, 343], [-18, 11, 361], 48],
    ["博文楼", [-79, 14, 83], [-44, 9, 52], [42, 12, 94], 46],
    ["敏学楼", [274, 25, -42], [306, 15, -85], [229, 10, -165], 49],
    ["膳香园（新饭）", [425, 6.4, -492], [406, 2.6, -518], [382, 3.6, -530], 48],
    ["弘毅楼（六教）", [271, 18, -455], [320, 10, -463], [385, 10, -387], 50],
    ["国学院天鹅湖", [-423, 15, 163], [-380, 7.5, 151], [-330, 10, 144], 48]
  ].map(([name, a, b, target, fov]) => ({
    name, a: new THREE.Vector3(...a), b: new THREE.Vector3(...b),
    target: new THREE.Vector3(...target), fov
  }));
  const cinema = { active: false, paused: false, index: 0, elapsed: 0, duration: 14 };
  const tourPanel = $("cinema"), takeBar = $("take-bar"), tourButton = $("toggle-cinema");
  const pauseButton = $("pause-tour");
  const shotButtons = takes.map((take, i) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = String(i + 1).padStart(2, "0") + " " + take.name;
    btn.addEventListener("click", () => selectTake(i));
    takeBar.append(btn);
    return btn;
  });
  function positionShot() {
    const take = takes[cinema.index];
    const t = cinema.elapsed / cinema.duration;
    const smooth = t*t*(3-2*t);
    camera.position.lerpVectors(take.a, take.b, smooth);
    camera.lookAt(take.target);
    tourPanel.style.setProperty("--progress", String(t));
    tourPanel.style.setProperty("--fade", String(cinema.paused ? 0 :
      Math.max(0, 1 - Math.min(cinema.fadeIn ? t : 1, 1-t)*24)));
  }
  function selectTake(i) {
    cinema.index = (i + takes.length) % takes.length;
    cinema.last = null;
    cinema.fadeIn = !cinema.paused;
    cinema.elapsed = cinema.paused ? 0 : .12;
    shotButtons.forEach((btn, j) => btn.setAttribute("aria-pressed", String(j === cinema.index)));
    shotButtons[cinema.index].scrollIntoView({block:"nearest", inline:"center", behavior:"smooth"});
    camera.fov = takes[cinema.index].fov;
    camera.updateProjectionMatrix();
    positionShot();
    updateHeroStreaming();
    updateSunShadow();
  }
  function pauseTour() {
    cinema.paused = !cinema.paused;
    cinema.fadeIn = false;
    cinema.last = null;
    pauseButton.textContent = cinema.paused ? "继续巡游" : "暂停巡游";
    pauseButton.setAttribute("aria-pressed", String(cinema.paused));
    positionShot();
  }
  function toggleCinema() {
    if (!loaded) return;
    keys.clear();
    drag = null;
    cinema.active = !cinema.active;
    document.body.classList.toggle("cinematic", cinema.active);
    tourButton.setAttribute("aria-pressed", String(cinema.active));
    tourPanel.hidden = !cinema.active;
    for (const el of document.querySelectorAll("main > :not(#cinema)")) el.inert = cinema.active;
    if (cinema.active) {
      cinema.saved = {
        position: camera.position.clone(), quaternion: camera.quaternion.clone(), fov: camera.fov,
        objects: [player, marker, navState.mesh, rideBikeGroup].filter(Boolean).map(o => [o,o.visible]),
        zones: new Map(heroZones.map(zone => [zone,zone.heroGroup?.visible]))
      };
      for (const [o] of cinema.saved.objects) o.visible = false;
      cinema.paused = false;
      pauseButton.textContent = "暂停巡游";
      pauseButton.setAttribute("aria-pressed","false");
      selectTake(0);
      pauseButton.focus({preventScroll:true});
    } else {
      const saved = cinema.saved;
      camera.position.copy(saved.position);
      camera.quaternion.copy(saved.quaternion);
      camera.fov = saved.fov;
      camera.updateProjectionMatrix();
      for (const [o,visible] of saved.objects) o.visible = visible;
      for (const [zone,wasVisible] of saved.zones) {
        if (zone.state === "ready") setHeroActive(zone, wasVisible ?? (heroDistance(zone)<=zone.loadRadius));
      }
      cinema.saved = null;
      updateSunShadow();
      drawMinimap();
      tourButton.focus({preventScroll:true});
    }
  }
  tourButton.addEventListener("click",toggleCinema);
  $("exit-tour").addEventListener("click",toggleCinema);
  pauseButton.addEventListener("click",pauseTour);

  const permitted = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "ShiftLeft", "ShiftRight"]);
  addEventListener("keydown", event => {
    if (dialog.open || locationsDialog.open || collegeDialog.open || cardDialog.open
      || event.altKey || event.ctrlKey || event.metaKey || event.target instanceof HTMLInputElement) return;
    if (event.code === "KeyV" || (cinema.active && event.code === "Escape")) {
      event.preventDefault();
      if (!event.repeat) toggleCinema();
      return;
    }
    if (cinema.active) {
      if (["Space","ArrowRight","ArrowLeft"].includes(event.code)) {
        event.preventDefault();
        if (!event.repeat) {
          if (event.code === "Space") pauseTour();
          else selectTake(cinema.index + (event.code === "ArrowRight" ? 1 : -1));
        }
      }
      return;
    }
    if (permitted.has(event.code)) { event.preventDefault(); keys.add(event.code); }
    if (event.repeat) return;
    if (event.code === "KeyE") interact();
    if (event.code === "KeyF") toggleBikeRide();
    if (event.code === "KeyQ") openKnowledge();
    if (event.code === "KeyM") openLocations();
    if (event.code === "KeyN") setLabelsEnabled(!labelsEnabled);
    if (event.code === "KeyC" && loaded) setCameraMode(cameraMode === "third" ? "first" : "third");
  });
  addEventListener("keyup", event => keys.delete(event.code));
  addEventListener("blur", () => keys.clear());
  addEventListener("resize", resize);

  for (const button of $("touch-move").querySelectorAll("button")) {
    const code = button.dataset.move;
    button.addEventListener("pointerdown", event => { button.setPointerCapture(event.pointerId); keys.add(code); });
    for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) button.addEventListener(ev, () => keys.delete(code));
  }
  $("touch-interact").addEventListener("click", interact);

  gl.domElement.tabIndex = 0;
  gl.domElement.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    gl.domElement.setPointerCapture(event.pointerId);
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  gl.domElement.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    yaw -= dx * 0.005;
    if (cameraMode === "first") {
      fpPitch = THREE.MathUtils.clamp(fpPitch - dy * 0.004, -1.05, 1.05);
    } else {
      pitch = THREE.MathUtils.clamp(pitch + dy * 0.004, 0.065, 1.04);
    }
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) {
    gl.domElement.addEventListener(ev, () => { drag = null; });
  }
  gl.domElement.addEventListener("wheel", event => {
    event.preventDefault();
    if (cameraMode === "first") {
      if (event.deltaY > 0) setCameraMode("third");
      return;
    }
    arrivalView = null;
    cameraDistance = THREE.MathUtils.clamp(cameraDistance + Math.sign(event.deltaY) * 0.5, 3.7, 10);
  }, { passive: false });

  for (const btn of todButtons) {
    btn.addEventListener("click", () => applyTimeOfDay(btn.dataset.tod));
  }
  toggleCameraButton.addEventListener("click", () => {
    if (loaded) setCameraMode(cameraMode === "third" ? "first" : "third");
  });
  toggleLabelsButton.addEventListener("click", () => setLabelsEnabled(!labelsEnabled));
  toggleQualityButton.addEventListener("click", () => {
    applyQuality(qualityMode === "high" ? "smooth" : "high");
  });
  qualityToastClose.addEventListener("click", () => {
    qualityToast.hidden = true;
    labelHudDirty = true;
  });
  cancelNavButton.addEventListener("click", () => stopNavigation(false));

  chooseCollegeBtn.addEventListener("click", () => openCollegeDialog(false));
  questNavBtn.addEventListener("click", () => {
    const spec = getCurrentStepSpec();
    if (spec.targetLoc) startNavigation(spec.targetLoc);
  });
  openCardBtn.addEventListener("click", openSouvenirCard);
  retakeCardBtn.addEventListener("click", () => renderSouvenirCard());

  minimapZoomBtn.addEventListener("click", () => {
    minimapState.zoomMode = minimapState.zoomMode === "follow" ? "overview" : "follow";
    minimapZoomBtn.textContent = minimapState.zoomMode === "follow" ? "局部" : "全校";
    drawMinimap();
  });
  minimapCollapseBtn.addEventListener("click", () => setMinimapCollapsed(!minimapState.collapsed));
  minimapCanvas.addEventListener("click", () => openLocations());

  // Fullmap canvas pan/zoom/click
  fullmapCanvas.addEventListener("pointerdown", ev => {
    fullmapCanvas.setPointerCapture(ev.pointerId);
    fullmapState.drag = { id: ev.pointerId, x: ev.clientX, y: ev.clientY };
    fullmapState.movedDist = 0;
  });
  fullmapCanvas.addEventListener("pointermove", ev => {
    if (fullmapState.drag?.id !== ev.pointerId) return;
    const dx = ev.clientX - fullmapState.drag.x;
    const dy = ev.clientY - fullmapState.drag.y;
    fullmapState.movedDist += Math.hypot(dx, dy);
    fullmapState.centerX -= dx / fullmapState.scale;
    fullmapState.centerZ -= dy / fullmapState.scale;
    fullmapState.drag = { id: ev.pointerId, x: ev.clientX, y: ev.clientY };
    drawFullmap();
  });
  fullmapCanvas.addEventListener("pointerup", ev => {
    if (fullmapState.drag?.id === ev.pointerId && fullmapState.movedDist < 6) {
      const rect = fullmapCanvas.getBoundingClientRect();
      const px = ev.clientX - rect.left;
      const py = ev.clientY - rect.top;
      let bestId = null;
      let bestDistSq = 22 * 22;
      for (const pin of fullmapState.pinScreenPositions) {
        const dSq = (pin.x - px) ** 2 + (pin.y - py) ** 2;
        if (dSq < bestDistSq) {
          bestDistSq = dSq;
          bestId = pin.id;
        }
      }
      if (bestId) selectFullmapLocation(locationById.get(bestId), false);
    }
    fullmapState.drag = null;
  });
  for (const ev of ["pointercancel", "lostpointercapture"]) {
    fullmapCanvas.addEventListener(ev, () => { fullmapState.drag = null; });
  }
  fullmapCanvas.addEventListener("wheel", ev => {
    ev.preventDefault();
    const rect = fullmapCanvas.getBoundingClientRect();
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const wx = fullmapState.centerX + (px - rect.width * 0.5) / fullmapState.scale;
    const wz = fullmapState.centerZ + (py - rect.height * 0.5) / fullmapState.scale;
    const factor = ev.deltaY < 0 ? 1.18 : 1 / 1.18;
    const nextScale = THREE.MathUtils.clamp(fullmapState.scale * factor, 0.12, 2.2);
    fullmapState.scale = nextScale;
    fullmapState.centerX = wx - (px - rect.width * 0.5) / nextScale;
    fullmapState.centerZ = wz - (py - rect.height * 0.5) / nextScale;
    drawFullmap();
  }, { passive: false });

  fullmapZoomInBtn.addEventListener("click", () => {
    fullmapState.scale = THREE.MathUtils.clamp(fullmapState.scale * 1.25, 0.12, 2.2);
    drawFullmap();
  });
  fullmapZoomOutBtn.addEventListener("click", () => {
    fullmapState.scale = THREE.MathUtils.clamp(fullmapState.scale / 1.25, 0.12, 2.2);
    drawFullmap();
  });
  fullmapResetBtn.addEventListener("click", resetFullmapView);

  mapSearchInput.addEventListener("input", () => {
    fullmapState.search = mapSearchInput.value;
    renderDestinationList();
  });

  $("ask").addEventListener("click", openKnowledge);
  openLocationsButton.addEventListener("click", openLocations);

  questTravelButton.addEventListener("click", () => {
    const spec = getCurrentStepSpec();
    if (spec.targetLoc) teleport(spec.targetLoc);
  });
  navQuestButton.addEventListener("click", () => {
    const spec = getCurrentStepSpec();
    if (spec.targetLoc) startNavigation(spec.targetLoc);
  });

  $("close").addEventListener("click", () => dialog.close());
  for (const dlg of [dialog, locationsDialog, collegeDialog, cardDialog]) {
    dlg.addEventListener("close", () => gl.domElement.focus());
  }
  $("reset").addEventListener("click", () => { if (loaded) resetPlayer(); });
  $("form").addEventListener("submit", event => { event.preventDefault(); askQuestion($("input").value); });
  for (const button of dialog.querySelectorAll(".examples button")) {
    button.addEventListener("click", () => askQuestion(button.textContent));
  }

  // --- Initial Setup & Async Asset Loading ---
  initLabelsLayer();
  setLabelsEnabled(true);
  setMinimapCollapsed(mobile);
  resize();
  updateHud();
  applyQuality(qualityMode);
  applyTimeOfDay(currentTod);
  rebuildStreetlamps(null);
  loadMinimapAssets();
  if (mobile) {
    showQualityToast("检测到移动端设备，已自动启用流畅模式与折叠小地图，可随时展开或切换高画质。");
  }

  // Non-blocking road graph fetch
  loadRoadGraph();

  const pmrem = new THREE.PMREMGenerator(gl);
  pmrem.compileEquirectangularShader();

  const groundPattern = /(场景底座|公开地图校区边界|珠科周边公开高程|道路|步道|路肩|斑马线|场地|标线|水体|湖岸|树地)/;
  const roadPattern = /(道路|标线|斑马线)/;
  const windowPattern = /(窗|玻璃|glass|window|emissive_window)/i;
  const lampPattern = /(路灯|streetlamp|emissive_streetlamp)/i;
  const nightAccentPattern = /emissive_night/i;
  const grassMacroPattern = /(华南草坪|花坛草|草坪底|grass|低地绿|远山)/i;
  const roadMacroPattern = /(沥青|道路|road|asphalt)/i;
  const masonryMacroPattern = /(红砖|深砖|浅赭砖|松园粉砖|花岗岩|石板路|水磨石|混凝土路缘|水泥台基|水岸石|walk|shore|trim)/i;

  // Rasterise actual horizontal projections once at 2 samples per metre.
  // 1 = lawn, 2 = occupied. A one-cell halo protects blades at curb edges.
  function makeMeadow(root, furniture) {
    if (mobile) return null;
    const side = 4400, scale = 2;
    const mask = new Uint8Array(side * 5400);
    const gx = x => (x + 1100) * scale, gz = z => (z + 1150) * scale;
    const a = new THREE.Vector3(), b = a.clone(), c = a.clone();
    function stamp(node, turf = false) {
      if (!node.isMesh) return;
      if (node.isInstancedMesh) {
        const matrix = new THREE.Matrix4();
        for(let i=0;i<node.count;i++) {
          node.getMatrixAt(i,matrix);
          a.setFromMatrixPosition(matrix.premultiply(node.matrixWorld));
          const x=Math.floor(gx(a.x)), z=Math.floor(gz(a.z));
          if(x>=0 && x<side && z>=0 && z<5400) mask[z*side+x]=2;
        }
        return;
      }
      const name = node.name + " " + (node.parent?.name || "");
      if (!turf && /场景底座|公开地图校区边界|周边山体|公开高程|植被实例|大王椰|榕树|远山/.test(name)) return;
      const {index, attributes:{position}} = node.geometry;
      if (!position) return;
      const mark = turf ? 1 : 2;
      const point = (v,i) => v.fromBufferAttribute(position,index ? index.getX(i) : i).applyMatrix4(node.matrixWorld);
      for (let i=0, len=(index || position).count; i<len; i+=3) {
        point(a,i); point(b,i+1); point(c,i+2);
        if (!turf && Math.max(a.y,b.y,c.y)<-.1 && !/水体/.test(name)) continue;
        let p=a,q=b,r=c;
        if(p.z>q.z) [p,q]=[q,p];
        if(q.z>r.z) [q,r]=[r,q];
        if(p.z>q.z) [p,q]=[q,p];
        const x=gx(p.x), y=gz(p.z), mid=gz(q.z), high=gz(r.z);
        if(high-y<.0001) continue;
        const slope=(gx(r.x)-x)/(high-y);
        for(let row=Math.max(0,Math.ceil(y-.5));row<Math.min(5400,high-.5);row++) {
          const h=row+.5, lo=h<mid?p:q, hi=h<mid?q:r;
          const left=x+(h-y)*slope;
          const right=gx(lo.x)+(h-gz(lo.z))*(hi.x-lo.x)/(hi.z-lo.z);
          const start=Math.max(0,Math.floor(Math.min(left,right)));
          const end=Math.min(side,Math.ceil(Math.max(left,right)));
          if(end>start) mask.fill(mark,row*side+start,row*side+end);
        }
      }
    }
    root.traverse(n => { if(n.name.includes("公开地图校区边界")) stamp(n,true); });
    root.traverse(n => stamp(n));
    furniture.updateMatrixWorld(true);
    furniture.traverse(n => stamp(n));
    const allowed = (x,z) => {
      const col=Math.floor(gx(x)), row=Math.floor(gz(z));
      if(col<1 || row<1 || col>=side-1 || row>=5399) return false;
      for(let n=(row-1)*side+col;n<=(row+1)*side+col;n+=side)
        if(mask[n-1]!==1 || mask[n]!==1 || mask[n+1]!==1) return false;
      return true;
    };
    const positions=[], colors=[], indices=[];
    for(let j=0;j<3;j++) {
      const angle=j*2.0944, dx=Math.cos(angle), dz=Math.sin(angle), k=j*5;
      for(const [h,w] of [[0,-.014],[0,.014],[.56,-.009],[.56,.009],[1,0]]) {
        const bend=.024+.094*h*h;
        positions.push(dx*bend-dz*w,h*(.148+j*.028),dz*bend+dx*w);
        colors.push(.032+h*.31,.091+h*.44,.013+h*.086);
      }
      indices.push(k,k+1,k+2,k+1,k+3,k+2,k+2,k+3,k+4);
    }
    const geo=new THREE.BufferGeometry();
    geo.setAttribute("position",new THREE.Float32BufferAttribute(positions,3));
    geo.setAttribute("color",new THREE.Float32BufferAttribute(colors,3));
    geo.setIndex(indices);
    const mat=new THREE.MeshBasicMaterial({vertexColors:true,side:THREE.DoubleSide});
    const wind={value:0};
    mat.onBeforeCompile = s => {
      s.uniforms.uWindTime=wind;
      s.vertexShader="uniform float uWindTime;\n"+s.vertexShader.replace("#include <begin_vertex>",`
        vec3 transformed = position;
        vec3 root=(modelMatrix*instanceMatrix[3]).xyz;
        float lift=position.y*position.y;
        float phase=dot(root.xz,vec2(.71,.39))+uWindTime*1.73;
        transformed.xz+=lift*vec2(.67*sin(phase)+.19*sin(phase*2.17),.32*cos(phase));
        transformed *= 1.-smoothstep(32.,48.,distance(cameraPosition,root));
      `);
    };
    const blades=new THREE.InstancedMesh(geo,mat,5600);
    blades.name="镜头草簇";
    blades.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    blades.frustumCulled=false;
    blades.count=0;
    scene.add(blades);
    const matrix=new THREE.Matrix4();
    const hash=(x,z) => {
      let v=Math.imul(x,0x1f123bb5)^Math.imul(z,0x54d4c17d);
      v=Math.imul(v^(v>>>16),0x45d9f3b);
      return ((v^(v>>>16))>>>0)/4294967296;
    };
    let lastX=Infinity,lastZ=Infinity;
    function update() {
      wind.value=time;
      blades.visible=qualityMode==="high" && camera.position.y<48;
      if(!blades.visible) return;
      const {x,z}=camera.position;
      if((lastX-x)**2+(lastZ-z)**2<3.24) return;
      lastX=x;lastZ=z;
      let count=0;
      // Fixed world lattice with deterministic thinning. Fill near rings first.
      const cx=Math.floor(x*3),cz=Math.floor(z*3);
      function emit(ix,iz) {
        if(count>=5600) return;
        const seed=hash(ix,iz);
        const px=(ix+.06+seed*.88)/3, pz=(iz+.06+hash(iz,ix)*.88)/3;
        const d2=(px-x)**2+(pz-z)**2;
        if(d2>2304 || hash(ix+913,iz)>Math.min(1,95/(d2+6)) || !allowed(px,pz)) return;
        matrix.makeRotationY(seed*6.283);
        matrix.scale(a.setScalar(.62+.67*hash(ix-47,iz)));
        matrix.setPosition(px,.013,pz);
        blades.setMatrixAt(count++,matrix);
      }
      for(let r=1;r<=145 && count<5600;r++) for(let d=-r;d<r;d++) {
        emit(cx+d,cz-r);emit(cx-d,cz+r);emit(cx+r,cz+d);emit(cx-r,cz-d);
      }
      blades.count=count;
      blades.instanceMatrix.needsUpdate=true;
    }
    return {blades,update,allowed,block(group){group.traverse(n=>stamp(n));lastX=Infinity;}};
  }
  let meadow=null;

  function injectMacroVariation(mat, kind) {
    if (!mat || mat.userData?._macroInjected) return;
    mat.userData._macroInjected = kind;
    mat.customProgramCacheKey = () => `macro_${kind}`;
    mat.onBeforeCompile = shader => {
      shader.vertexShader = shader.vertexShader
        .replace(
          "#include <common>",
          "#include <common>\nvarying vec3 vMacroWorldPos;"
        )
        .replace(
          "#include <project_vertex>",
          `#include <project_vertex>
vec4 macroWp = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
  macroWp = instanceMatrix * macroWp;
#endif
macroWp = modelMatrix * macroWp;
vMacroWorldPos = macroWp.xyz;`
        );
      let macroLogic = "";
      if (kind === "grass") {
        macroLogic = `
vec2 ground = vMacroWorldPos.xz;
float viewM = distance(cameraPosition, vMacroWorldPos);
float detail = 1. - smoothstep(4.,35.,viewM);
vec2 warp = vec2(macroFbm(ground*.015),macroFbm(ground*.022+vec2(31.,-72.)));
vec2 field = ground + (warp-.5)*14.;
vec2 diagonal = mat2(.788,.616,-.616,.788)*field;
float low = macroFbm(diagonal*.031+warp);
float mComb = .66*low+.34*macroFbm(field*.128)-.5;
float blade = macroNoise(field*vec2(110.,37.))-.5;
#ifdef USE_MAP
  vec3 nearGrass = texture2D(map,diagonal*.273).rgb;
  vec3 softGrass = texture2D(map,field*.099+diagonal*.017).rgb;
  vec3 turf = mix(softGrass,nearGrass,detail);
  diffuseColor.rgb *= turf/max(sampledDiffuseColor.rgb,vec3(.016));
#endif
float hue = smoothstep(-.32,.32,mComb);
diffuseColor.rgb *= mix(vec3(1.11,.90,.76),vec3(.86,1.04,.91),hue)
  * (1. + blade*detail*.26 + mComb*.32);`;
      } else if (kind === "road") {
        macroLogic = `
float m1 = macroFbm(vMacroWorldPos.xz * 0.075);
float m2 = macroFbm(vMacroWorldPos.xz * 0.28 + vec2(-11.4, 23.7));
float mComb = (m1 * 0.6 + m2 * 0.4) - 0.5;
// Warm aggregate and patchy wear on the gate approach (344627, 759c90).
float gateMix = 1.0 - smoothstep(24., 130., distance(vMacroWorldPos.xz, vec2(287.,601.)));
float aggregate = macroNoise(vMacroWorldPos.xz*45.) - .5;
float nearDetail = 1.0 - smoothstep(2.,15.,length(vViewPosition));
diffuseColor.rgb *= mix(vec3(1.),vec3(1.18,1.04,.97),gateMix)
  * (1.0 + mComb * .25 + aggregate * nearDetail * .24);`;
      } else {
        macroLogic = `
float m1 = macroFbm(vMacroWorldPos.xz * 0.16 + vec2(vMacroWorldPos.y * 0.25, 0.0));
float mComb = m1 - 0.5;
diffuseColor.rgb *= vec3(1.0 + mComb * 0.12, 1.0 + mComb * 0.10, 1.0 + mComb * 0.08);`;
      }
      if (kind === "granite") {
        // Metre-scale joints and mineral flecks fade out before they alias.
        macroLogic += `
vec2 slab = vMacroWorldPos.xz / vec2(1.2, .6);
vec2 footprint = max(fwidth(slab), vec2(.0001));
vec2 edge = .5 - abs(fract(slab) - .5);
vec2 joints = 1.0 - smoothstep(vec2(0.), vec2(.004,.008) + footprint, edge);
float joint = max(joints.x,joints.y) * (1.0 - smoothstep(.01,.1,max(footprint.x,footprint.y)));
float grain = (macroNoise(vMacroWorldPos.xz * 95.) - .5) * (1.0 - smoothstep(2.,12.,length(vViewPosition)));
diffuseColor.rgb *= vec3(.95,.98,1.03) * (.96 + .08 * macroHash(floor(slab)) + .38 * grain - .20 * joint);`;
      }
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <common>",
          `#include <common>
varying vec3 vMacroWorldPos;
float macroHash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
float macroNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(macroHash(i), macroHash(i + vec2(1.0, 0.0)), u.x),
    mix(macroHash(i + vec2(0.0, 1.0)), macroHash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}
float macroFbm(vec2 p) {
  return 0.65 * macroNoise(p) + 0.35 * macroNoise(p * 2.17 + 5.2);
}`
        )
        .replace(
          "#include <map_fragment>",
          `#include <map_fragment>${macroLogic}
float surfaceLuma = dot(diffuseColor.rgb, vec3(.2126,.7152,.0722));
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(surfaceLuma), ${kind === "grass" ? "0.22" : "0.085"});`
        )
        .replace("#include <roughnessmap_fragment>", `#include <roughnessmap_fragment>
float wet = smoothstep(-.31,.21,mComb);
roughnessFactor = clamp(roughnessFactor - wet * ${kind === "road" ? "0.21" : kind === "grass" ? "0.02" : "0.18"}, .32, 1.);`)
        .replace("#include <fog_fragment>", `
#ifdef USE_FOG
  float coastDepth = vFogDepth * (1.0 + .32 * exp(-max(vMacroWorldPos.y,0.) / 9.));
  float coastFog = 1.0 - exp(-fogDensity * fogDensity * coastDepth * coastDepth);
  gl_FragColor.rgb = mix(gl_FragColor.rgb, fogColor, coastFog);
#endif`);

    };
    mat.needsUpdate = true;
  }

  Promise.all([
    loader.loadAsync("assets/campus-exterior.glb", trackProgress("campus")).then(r => { markAssetDone("campus"); return r; }),
    loader.loadAsync("assets/buildings/street_furniture.glb", trackProgress("street")).then(r => { markAssetDone("street"); return r; }),
    loader.loadAsync("assets/zhuxiaoke.glb", trackProgress("hero")).then(r => { markAssetDone("hero"); return r; }),
    hdrLoader.loadAsync("assets/env/qwantani_morning_puresky_1k.hdr", trackProgress("hdrMorning")).then(t => { markAssetDone("hdrMorning"); return t; }),
    hdrLoader.loadAsync("assets/env/qwantani_sunset_puresky_1k.hdr", trackProgress("hdrSunset")).then(t => { markAssetDone("hdrSunset"); return t; })
  ]).then(([campus, street, hero, hdrMorning, hdrSunset]) => {
    refreshLoadProgress("正在构建校园光影与水体…");

    hdrMorning.mapping = THREE.EquirectangularReflectionMapping;
    hdrSunset.mapping = THREE.EquirectangularReflectionMapping;
    envMaps.morning = pmrem.fromEquirectangular(hdrMorning);
    envMaps.sunset = pmrem.fromEquirectangular(hdrSunset);
    hdrMorning.dispose();
    hdrSunset.dispose();
    pmrem.dispose();

    scene.add(campus.scene);
    scene.add(street.scene);
    campus.scene.updateMatrixWorld(true);
    meadow=makeMeadow(campus.scene,street.scene);

    const seenWindowMats = new Set();
    const seenLampMats = new Set();
    const seenAccentMats = new Set();
    const _bikeMat4 = new THREE.Matrix4();
    const _bikeWorldMat = new THREE.Matrix4();
    const _bikePos = new THREE.Vector3();
    const pushBikeAnchor = (x, z) => {
      for (let i = 0; i < bikeAnchors.length; i++) {
        if ((bikeAnchors[i].x - x) ** 2 + (bikeAnchors[i].z - z) ** 2 < 0.25) return;
      }
      bikeAnchors.push({ x, z });
    };

    campus.scene.traverse(node => {
      if (typeof node.userData.ceremonialSites === "string") {
        ceremonialSites = JSON.parse(node.userData.ceremonialSites).map(([x, z]) => ({ x, z }));
      }
      if (node.name?.includes("共享单车") || node.parent?.name?.includes("共享单车")) {
        if (node.isInstancedMesh) {
          for (let i = 0; i < node.count; i++) {
            node.getMatrixAt(i, _bikeMat4);
            _bikeWorldMat.multiplyMatrices(node.matrixWorld, _bikeMat4);
            _bikePos.setFromMatrixPosition(_bikeWorldMat);
            pushBikeAnchor(_bikePos.x, _bikePos.z);
          }
        } else if (node.isMesh) {
          node.getWorldPosition(_bikePos);
          pushBikeAnchor(_bikePos.x, _bikePos.z);
        }
      }
      for (const hz of heroZones) {
        if (matchesLowDetail(hz, node)) {
          hz.lod0Nodes.push(node);
        }
      }
      if (!node.isMesh && !node.userData.osm_id) return;
      if (node.name.includes("场景底座")) floor = node;
      if (node.isMesh && roadPattern.test(node.name)) {
        roadMeshes.push({ mesh: node, box: new THREE.Box3().setFromObject(node) });
      }
      if (node.name.includes("水体")) {
        water.push({ mesh: node, box: new THREE.Box3().setFromObject(node) });
        const wMat = createWaterMaterial(node);
        node.material = wMat;
        waterMaterials.push(wMat);
        node.castShadow = false;
        node.receiveShadow = true;
        return;
      }
      if (node.userData.osm_id || (node.isMesh && /南一门.*红碑/.test(node.parent?.name || node.name))) {
        const bEntry = { mesh: node, box: new THREE.Box3().setFromObject(node) };
        bodies.push(bEntry);
        for (const hz of heroZones) {
          if (matchesLowDetail(hz, node)) {
            hz.lod0Bodies.push(bEntry);
          }
        }
      }

      if (node.isMesh) {
        const isGround = groundPattern.test(node.name);
        node.castShadow = !isGround;
        node.receiveShadow = true;

        const mats = Array.isArray(node.material) ? node.material : [node.material];
        for (const mat of mats) {
          if (!mat) continue;
          if (mat.transparent && mat.map && !mat.alphaTest) {
            mat.alphaTest = 0.35;
            mat.side = THREE.DoubleSide;
          }
          if (mat.name && windowPattern.test(mat.name) && !seenWindowMats.has(mat) && "emissive" in mat) {
            seenWindowMats.add(mat);
            if ("roughness" in mat) mat.roughness = 0.08;
            if ("metalness" in mat) mat.metalness = 0.18;
            if ("envMapIntensity" in mat) mat.envMapIntensity = 1.78;
            mat.needsUpdate = true;
            windowMaterials.push({
              mat,
              origEmissive: mat.emissive.clone(),
              origIntensity: mat.emissiveIntensity ?? 1
            });
          } else if (mat.name && /(镜面不锈钢|globeRing|steel|冷灰金属)/i.test(mat.name) && "envMapIntensity" in mat) {
            mat.envMapIntensity = 1.5;
            mat.needsUpdate = true;
          } else if (mat.name && lampPattern.test(mat.name) && !seenLampMats.has(mat) && "emissive" in mat) {
            seenLampMats.add(mat);
            lampMaterials.push({
              mat,
              origEmissive: mat.emissive.clone(),
              origIntensity: mat.emissiveIntensity ?? 1
            });
          } else if (mat.name && nightAccentPattern.test(mat.name) && !seenAccentMats.has(mat) && "emissive" in mat) {
            seenAccentMats.add(mat);
            nightAccentMaterials.push({
              mat,
              origEmissive: mat.emissive.clone(),
              origIntensity: mat.emissiveIntensity ?? 1
            });
          }
          if (mat.name) {
            if (/(水磨石|水岸石|石灰白)/i.test(mat.name) && "roughness" in mat) {
              mat.roughness = 0.82;
              mat.metalness = 0;
              mat.envMapIntensity = 0.55;
            }
            if (grassMacroPattern.test(mat.name)) injectMacroVariation(mat, "grass");
            else if (roadMacroPattern.test(mat.name) && mat.isMeshStandardMaterial) {
              // Keep aggregate detail, without a grazing-angle wet specular mask.
              mat.roughnessMap = null;
              mat.roughness = .97;
              mat.metalness = 0;
              mat.normalScale.setScalar(.18);
              mat.envMapIntensity = .48;
              mat.needsUpdate = true;
            }
            else if (/水磨石|石板路|花岗岩/.test(mat.name) && mat.isMeshStandardMaterial) injectMacroVariation(mat, "granite");
            else if (masonryMacroPattern.test(mat.name)) injectMacroVariation(mat, "masonry");
          }
        }
      }
    });

    if (!floor || bodies.length < 80) throw new Error("校园地面或建筑碰撞数据缺失");

    const limbs = new Map();
    hero.scene.rotation.y = Math.PI; // Blender +Y forward -> Three.js +Z forward
    hero.scene.traverse(node => {
      if (node.isMesh) {
        node.castShadow = true;
        node.receiveShadow = true;
        if (node.isSkinnedMesh) node.frustumCulled = false;
      }
      if (["Leg_L", "Leg_R", "Arm_L", "Arm_R"].includes(node.name)) limbs.set(node.name, node);
    });
    const mixer = hero.animations?.length ? new THREE.AnimationMixer(hero.scene) : null;
    const actions = new Map();
    if (mixer) {
      for (const clip of hero.animations) {
        const act = mixer.clipAction(clip);
        act.setLoop(THREE.LoopRepeat, Infinity);
        actions.set(clip.name, act);
      }
    }
    rig = {
      mesh: hero.scene,
      limbs,
      mixer,
      actions,
      activeAction: null,
      activeAnimName: null
    };
    if (actions.has("Idle")) {
      playHeroAnim("Idle", 0.01);
    } else if (actions.size > 0) {
      playHeroAnim(actions.keys().next().value, 0.01);
    }
    player.add(hero.scene);

    loaded = true;
    tourButton.disabled = false;
    openLocationsButton.disabled = false;
    rebuildStreetlamps(navGraph);
    applyTimeOfDay(currentTod);
    applyQuality(qualityMode);
    player.rotation.y = yaw;
    updateCamera(1);
    pending.hidden = true;
    drawMinimap();
  }).catch(error => {
    console.error(error);
    loadingText.textContent = "未能载入 3D 资产。可以从顶部继续打开问答助手。";
    loadingBar.hidden = true;
    loadingPct.hidden = true;
  });

  let debugInspectPose = null;

  // Expose read-only diagnostic fields for inspection without mutating gameplay
  window.__campusApp = {
    setInspectPose(cx, cy, cz, lx, ly, lz) {
      debugInspectPose = { cx, cy, cz, lx, ly, lz };
    },
    clearInspectPose() {
      debugInspectPose = null;
    },
    setQuality(mode) { applyQuality(mode); },
    setTimeOfDay(tod) { applyTimeOfDay(tod); },
    get minimapReady() { return minimapState.ready; },
    get visibleLabelCount() { return visibleLabelCount; },
    get selectedCollege() { return selectedCollege ? selectedCollege.name : null; },
    get onboardingStep() { return onboardingStep; },
    get roadLampCollisions() { return roadLampCollisions; },
    get state() {
      return {
        loaded,
        cinema: { active: cinema.active, paused: cinema.paused, index: cinema.index,
          elapsed: cinema.elapsed, eye: camera.position.toArray() },
        tod: currentTod,
        qualityMode,
        cameraMode,
        labelsEnabled,
        visibleLabelCount,
        minimapReady: minimapState.ready,
        minimapImageLoaded: minimapState.imageLoaded,
        selectedCollege: selectedCollege ? selectedCollege.name : null,
        selectedCollegeBatch: selectedCollege ? selectedCollege.day : null,
        onboardingStep,
        onboardingComplete,
        stage: onboardingComplete ? "complete" : `step-${onboardingStep}`,
        bodiesCount: bodies.length,
        roadMeshesCount: roadMeshes.length,
        waterCount: water.length,
        waterCenters: water.map(w => {
          const c = new THREE.Vector3();
          w.box.getCenter(c);
          return { name: w.mesh.name, x: Math.round(c.x * 10) / 10, z: Math.round(c.z * 10) / 10 };
        }),
        windowMatCount: windowMaterials.length,
        lampCount: lampPositions.length,
        roadLampCollisions,
        bikeCount: bikeAnchors.length,
        isRidingBike,
        nearBike: Boolean(findNearestBike()),
        hasNavGraph: Boolean(navGraph),
        navActive: navState.active,
        navTarget: navState.name,
        lastQaMode,
        lastQaActionCount,
        playerPos: [player.position.x, player.position.y, player.position.z],
        cameraPos: [camera.position.x, camera.position.y, camera.position.z],
        heroVisible: rig?.mesh?.visible ?? null,
        heroAnim: rig?.activeAnimName ?? null,
        heroAnimNames: rig?.actions ? Array.from(rig.actions.keys()) : [],
        pixelRatio: gl.getPixelRatio(),
        shadowEnabled: gl.shadowMap.enabled,
        shadowMapRes,
        postProcessingEnabled: usePostProcessing,
        gtaoEnabled: gtaoPass.enabled,
        bloomEnabled: bloomPass.enabled,
        fogType: scene.fog?.isFogExp2 ? "FogExp2" : "Fog",
        heroStreaming: heroZones.map(z => ({ id: z.id, state: z.state, visible: z.heroGroup?.visible ?? false }))
      };
    },
    get lamps() {
      return lampPositions.map(p => ({ x: Math.round(p.x * 10) / 10, z: Math.round(p.z * 10) / 10 }));
    },
    get locations() {
      return CAMPUS_LOCATIONS.map(l => ({ id: l.id, name: l.name, category: l.category }));
    }
  };

  function heroDistance(zone) {
    const { x, z } = cinema.active ? camera.position : player.position;
    const primary = Math.hypot(x - zone.centerX, z - zone.centerZ);
    if (!zone.secondCenter) return primary;
    const [cx, cz] = zone.secondCenter;
    return Math.min(primary, Math.hypot(x - cx, z - cz));
  }

  function setHeroActive(zone, active) {
    zone.heroGroup.visible = active;
    for (const node of zone.lod0Nodes) node.visible = !active;
    const remove = active ? zone.lod0Bodies : zone.heroBodies;
    const add = active ? zone.heroBodies : zone.lod0Bodies;
    for (const entry of remove) {
      const idx = bodies.indexOf(entry);
      if (idx >= 0) bodies.splice(idx, 1);
    }
    for (const entry of add) if (!bodies.includes(entry)) bodies.push(entry);
  }

  function updateHeroStreaming() {
    for (const hz of heroZones) {
      const dist = heroDistance(hz);
      if (hz.state === "idle" && dist <= hz.loadRadius) {
        hz.state = "loading";
        loader.loadAsync(hz.url).then(gltf => {
          hz.heroGroup = gltf.scene;
          hz.heroGroup.updateMatrixWorld(true);
          meadow?.block(hz.heroGroup);
          const localSeenWin = new Set();
          hz.heroGroup.traverse(n => {
            if (!n.isMesh) return;
            n.castShadow = true;
            n.receiveShadow = true;
            const mats = Array.isArray(n.material) ? n.material : [n.material];
            for (const m of mats) {
              if (!m) continue;
              if (m.transparent && m.map && !m.alphaTest) {
                m.alphaTest = 0.35;
                m.side = THREE.DoubleSide;
                m.needsUpdate = true;
              }
              if (/砖|brick|mingde|bowen|zhishan|minxue/i.test(m.name) && !windowPattern.test(m.name)) {
                injectMacroVariation(m, "masonry");
              }
              if (m.name && windowPattern.test(m.name) && !localSeenWin.has(m) && "emissive" in m) {
                localSeenWin.add(m);
                if ("roughness" in m) m.roughness = 0.08;
                if ("metalness" in m) m.metalness = 0.18;
                if ("envMapIntensity" in m) m.envMapIntensity = 1.78;
                m.needsUpdate = true;
                windowMaterials.push({
                  mat: m,
                  origEmissive: m.emissive.clone(),
                  origIntensity: m.emissiveIntensity ?? 1
                });
              }
            }
            if (!/竹林|植被/.test(n.name || "")) {
              const bEntry = { mesh: n, box: new THREE.Box3().setFromObject(n) };
              hz.heroBodies.push(bEntry);
            }
          });
          scene.add(hz.heroGroup);
          // The player may already have left while the request was in flight.
          setHeroActive(hz, heroDistance(hz) <= hz.unloadRadius);
          hz.state = "ready";
          applyTimeOfDay(currentTod);
        }).catch(err => {
          console.warn("[HeroStreaming] Failed to load", hz.url, err);
          hz.state = "error";
        });
      } else if (hz.state === "ready" && hz.heroGroup) {
        const active = dist <= hz.unloadRadius;
        if (active !== hz.heroGroup.visible) setHeroActive(hz, active);
      }
    }
  }

  let minimapFrameTick = 0;
  gl.setAnimationLoop(timestamp => {
    timer.update(timestamp);
    const dt = Math.min(timer.getDelta(), 0.042);
    time += dt;
    sky.material.uniforms.time.value = time;
    for (let i = 0; i < waterMaterials.length; i++) {
      waterMaterials[i].uniforms.uTime.value = time;
    }
    if (navState.material) {
      navState.material.uniforms.uTime.value = time;
    }
    if (loaded && cinema.active) {
      if (!cinema.paused) {
        cinema.elapsed += Math.min(.25, (timestamp - (cinema.last ?? timestamp)) / 1000);
        cinema.last = timestamp;
        if (cinema.elapsed >= cinema.duration) selectTake(cinema.index + 1);
        else positionShot();
        if ((minimapFrameTick++ & 15) === 0) updateHeroStreaming();
      }
    } else if (loaded) {
      if (!dialog.open && !locationsDialog.open && !collegeDialog.open && !cardDialog.open) walk(dt);
      if (rig?.mixer) rig.mixer.update(dt);
      refreshProximity();
      if ((minimapFrameTick & 15) === 0) updateHeroStreaming();
      marker.userData.arrow.position.y = 1.52 + Math.sin(time * 4) * 0.19;
      if (debugInspectPose) {
        camera.position.set(debugInspectPose.cx, debugInspectPose.cy, debugInspectPose.cz);
        camera.lookAt(debugInspectPose.lx, debugInspectPose.ly, debugInspectPose.lz);
      } else {
        updateCamera(1 - Math.exp(-dt * 10));
      }
      updateFloatingLabels();
      if ((minimapFrameTick++ & 3) === 0) drawMinimap();
    }
    renderFrame();
  });
}
