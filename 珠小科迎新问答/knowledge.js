(function (root) {
  const guide = "https://zsb.zcst.edu.cn/_upload/article/files/18/38/ccbe6b894f1aa1ea770e7053ff3e/1d18330e-4df2-4ed5-9d3f-8c4db9c3f9a8.pdf";
  const admission = "https://zsb.zcst.edu.cn/2026/0713/c4470a193167/page.htm";
  const course = "https://jx.zcst.edu.cn/2026/0820/c1319a193643/page.htm";
  const schoolNews = "https://www.zcst.edu.cn/_t3/2026/0826/c4604a193815/page.htm";
  const source = (title, url, detail) => ({ title, url, detail });
  const onboarding = (page, topic) => source("2026 年新生入学须知", guide + "#page=" + page, "招生网 · 第 " + page + " 页 · " + topic);
  const elective = topic => source("2026–2027 学年第 1 学期新生选课通知", course, "教务处 · " + topic);
  const enrollment = source("2026 年新生入学须知发布页", admission, "招生网 · 招生咨询入口");
  const assistance = source("筑梦计划基金使用管理办法及附件", "https://zsb.zcst.edu.cn/2021/0617/c4655a161739/page.htm", "招生网 · 校内无息助学贷款");
  const departments = [
    { day: "8 月 24 日", names: ["金融与贸易学院", "文学院", "商学院", "电子信息工程学院", "物流管理与工程学院", "美术设计与建筑学院"], aliases: ["金融与贸易", "金融学院", "文学院", "商学院", "电子信息", "物流管理与工程", "物流学院", "美术设计", "建筑学院"] },
    { day: "8 月 25 日", names: ["计算机学院", "智能制造与航空学院", "音乐舞蹈学院", "生命科学学院", "大数据学院", "旅游与公共管理学院", "健康学院", "外国语学院", "体育科学学院"], aliases: ["计算机学院", "计算机类", "智能制造", "音乐舞蹈", "生命科学", "大数据学院", "旅游与公共管理", "旅管学院", "旅管", "酒店管理", "旅游管理", "健康学院", "外国语", "体育科学", "体育学院"] }
  ];
  const entries = [
    {
      id: "check-in", category: "报到", title: "本科新生报到时间", relatedLocationId: "迎新报到服务区", aliases: ["什么时候报到", "几号报到", "报到时间", "哪天报道", "什么时候开学", "入学时间", "报到日期", "新生报道", "新生报到", "怎么报到", "报到流程"],
      summary: "2026 级普通本科新生集中报到是 8 月 22 日至 23 日。个人到校时间以录取通知书安排为准。",
      details: ["当年交通指引列出的手续办理时段为 8 月 22 日 08:30–18:30，8 月 23 日 08:30–18:00。", "完成线上报到并已选宿舍的同学，可到所选宿舍楼办理入住。", "线上未办完的同学，先在迎新现场办报到手续，再按学校安排入住。"],
      sources: [onboarding(1, "报到时间"), onboarding(2, "线上报到与入住"), onboarding(11, "现场办理时段"), source("学校 2026 级迎新报道", schoolNews, "学校官网 · 集中报到日期")]
    },
    {
      id: "materials", category: "报到", title: "报到材料", relatedLocationId: "东门地球仪", aliases: ["报到材料", "需要带什么", "报到带什么", "报到当天要带", "入学带什么", "报到拿什么", "报到的证件", "报到证件", "照片几张", "证件照", "资料清单", "报到要带", "报道要带"],
      summary: "入学须知明确要求携带录取通知书，并准备近期免冠半身白底彩照，同一底版的 1 寸、2 寸各 4 张。",
      details: ["个人携带的档案在入学后交给所属学院辅导员，邮寄档案应按须知的 EMS 地址办理。", "有户口迁移、党团关系等事项的同学，另按对应章节和学院通知准备材料。"],
      sources: [onboarding(1, "录取通知书"), onboarding(5, "档案材料"), onboarding(9, "照片规格")]
    },
    {
      id: "dorm", category: "住宿", title: "本科新生宿舍与床位", relatedLocationId: "梅园宿舍区", aliases: ["宿舍", "寝室", "几人间", "空调", "床位", "住宿", "床是多大", "床垫"],
      summary: "2026 级普通本科《入学须知》列明空调四人间，住宿费为 3000 元/学年，水电费另计。",
      details: ["当年的自选宿舍预计安排在 8 月 16 日至 18 日，具体以“珠科学声”和学院新生群的通知为准。", "已经选床位的请保留通知短信。没提前选宿舍的，报到时可由迎新现场安排。", "宿舍床铺规格为 1.9 米 × 0.9 米。"],
      sources: [onboarding(1, "住宿费及房型"), onboarding(3, "自选宿舍"), onboarding(4, "现场安排"), onboarding(7, "床铺规格")]
    },
    {
      id: "military-clothes", category: "军训", title: "军训服装购买安排", aliases: ["军训服", "军服", "迷彩服", "军训衣服", "军训服装", "服装在哪领", "军训装备"],
      state: "partial",
      summary: "入学须知写明，军训服装由招标中标单位提供，新生报到后按学校发布的安排购买。",
      details: ["已核实的公开资料没有列出具体时间、地点或价格。请查“珠科学声”或所属学院新生群当时的通知。"],
      sources: [onboarding(4, "军训服装")]
    },
    {
      id: "military-dates", category: "军训", title: "军训安排", relatedLocationId: "五环体育馆", aliases: ["军训", "军训时间", "军训哪天", "军训几天", "军训什么时候", "训练多久"],
      summary: "2026 年入学须知写明，2026 级军训初定 8 月 27 日至 9 月 12 日。",
      details: ["学校报道记录了 8 月 27 日的军训动员大会及 9 月 12 日的总结大会。个人训练地点和分队安排请核对学院通知。"],
      sources: [onboarding(4, "军训初定日期"), source("2026 级军训动员大会", "https://www.zcst.edu.cn/2026/0829/c4675a193889/page.htm", "学校官网 · 8 月 27 日"), source("2026 级军训总结大会", "https://www.zcst.edu.cn/2026/0914/c4675a194946/page.htm", "学校官网 · 9 月 12 日")]
    },
    {
      id: "course-time", category: "选课", title: "新生选课开放时间", aliases: ["选课", "选课时间", "什么时候选课", "选课几点", "预选", "补选", "退选", "抢课", "选课开放"],
      sources: [elective("第三、四节 · 分批时间、预选及退补选")]
    },
    {
      id: "course-system", category: "选课", title: "教务系统与选课操作", aliases: ["教务系统", "教务网站", "怎么选课", "怎样选课", "选课怎么操作", "在哪选课", "选课入口", "选课网址", "个人课表", "课表怎么查", "怎么选体育课", "选体育"],
      summary: "在教务系统登录后，进入「自主选课」并点查询。体育课在「板块课」，专业任选课在「专业选修」，通识任选课在「公共选修」。",
      details: ["预选阶段可以加入购物车，正式开放后仍须勾选课程并提交。", "个人课表可在「选课 → 学生课表查询」查看。"],
      sources: [elective("第一、二、四节 · 系统与操作"), source("教务管理系统", "https://jw.zcst.edu.cn/", "官方登录入口")]
    },
    {
      id: "loan", category: "资助", title: "助学贷款与学校资助", aliases: ["助学贷款", "助学贷", "生源地", "贷款回执", "校内无息", "国家助学贷款", "绿色通道", "奖助贷"],
      summary: "2026 级已办生源地助学贷款的新生，按当年指南在 8 月 20 日前通过指南上的问卷提交贷款回执照片等材料。",
      details: ["提交后留意学校缴费平台，指南预计约 3 个工作日可查看扣除获批贷款部分后的应缴学费。校方咨询电话为 0756-7626375。", "校内无息助学贷款是另一项资助。学校规定，符合困难认定及其他条件的学生可申请，款项用于缴纳本人学费，流程以学生处通知和管理办法为准。"],
      sources: [onboarding(4, "生源地助学贷款回执"), assistance]
    },
    {
      id: "transfer", category: "教务", title: "本科转专业", aliases: ["转专业", "换专业", "改专业", "转系", "转到其他专业"],
      summary: "通过高考录取的在籍全日制学生，符合条件时在校期间有一次转专业机会。通常按当年通知，在春季开学前通过教务系统报名。",
      details: ["艺术、体育、音乐等类别有适用范围限制，舞蹈编导不可转入或转出。部分录取类型以及休学、保留学籍等情形也有限制。", "非一年级申请者须降至一年级转，实际资格和报名日期以教务处当次通知为准。"],
      sources: [source("本科学生转专业实施办法（试行）", "https://zsb.zcst.edu.cn/2021/0617/c4655a161740/page.htm", "招生网 · 第二至第四条")]
    },
    {
      id: "campus-card", category: "校园生活", title: "校园卡遗失与补办", aliases: ["校园卡", "一卡通", "卡掉了", "学生卡丢", "校园卡挂失", "补办卡", "饭卡"],
      state: "partial",
      summary: "目前收录的材料不足以确认当前的挂失入口、补办窗口和工本费。",
      details: ["请联系辅导员或学校办事大厅确认挂失与补办方式。如果涉及绑定支付，先通过本人使用的官方支付渠道管理绑定。"],
      sources: [source("学校官网 · 校内办事入口", "https://www.zcst.edu.cn/", "校内办事入口")]
    },
    {
      id: "dining", category: "校园生活", title: "校园食堂", relatedLocationId: "第一饭堂", aliases: ["食堂", "饭堂", "餐厅", "吃饭", "膳香园", "知味园", "几个食堂"],
      state: "partial",
      summary: "学校官网的校园风光资料展示了膳香园和知味园，校内还设有第一饭堂等餐饮区。",
      details: ["现有公开页面不是完整餐厅清单，无法据此确认食堂总数或当日营业时间。具体窗口菜品及营业时段以学校官方及后勤处通知为准。"],
      sources: [source("学校官网 · 校园风光", "https://www.zcst.edu.cn/xyfg_4603/list.htm", "膳香园、知味园"), source("学校后勤处", "https://hq.zcst.edu.cn/", "校园后勤服务")]
    },
    {
      id: "travel", category: "来校", title: "来校交通与校址", relatedLocationId: "东门", aliases: ["珠海站", "拱北", "怎么到学校", "去学校", "学校地址", "校门", "机场", "接站", "公交", "打车", "高铁", "来校路线", "交通"],
      summary: "按 2026 年入学交通指引，从珠海站（拱北）可换乘城轨至三灶东站，或乘机场快线到珠海科技学院。",
      details: ["从珠海机场出发，指南列出的公共交通是机场站乘城轨到三灶东站，或乘 207、504 路公交到珠海科技学院站。", "学校地址为珠海市金湾区三灶镇安基东路 8 号。线路、班次及临时接驳安排请按出发当天信息复核。"],
      sources: [onboarding(11, "珠海站、珠海机场到校路线"), onboarding(12, "市区路线")]
    },
    {
      id: "fees", category: "报到", title: "2026 级收费与缴费", aliases: ["学费", "怎么缴费", "怎么交钱", "支付宝缴费", "缴费方式", "缴费截止", "电子发票", "交学费"],
      summary: "2026 级本科入学须知列出的学费按专业分档为每学年 31000、34000 或 38000 元。住宿费另计。",
      details: ["视觉传达设计、动画、艺术与科技、音乐表演、舞蹈编导、音乐学列为 34000 元/学年。数据科学与大数据技术列为 38000 元/学年，其余按该须知列明的标准核对。", "当年须知要求通过支付宝校园缴费办理。请用学校发布的入口核对本人账单；特殊项目可查收费公示。"],
      sources: [onboarding(1, "收费标准和官方缴费指引"), source("2026 级新生收费标准公示表", "https://xxgk.zcst.edu.cn/2026/0629/c268a192897/page.htm", "学校信息公开网")]
    },
    {
      id: "motto", category: "校园生活", title: "学校校训", aliases: ["校训", "校风"],
      summary: "学校校训是「爱国、勤奋、和谐、创新」。",
      details: [],
      sources: [source("学校 2026 级迎新报道", schoolNews, "学校官网 · 校训")]
    },
    {
      id: "admission-group", category: "报到", title: "学院新生群及联系方式", aliases: ["新生群", "入学群", "迎新群", "辅导员怎么联系", "辅导员电话", "招生电话", "学院电话", "咨询电话", "qq群"],
      summary: "2026 级本科新生请查看官方入学须知第 2–3 页，按学院和专业核对 QQ 群及学工办电话。",
      details: ["收到录取通知书后，可通过所属学院的官方新生群联系辅导员。招生网咨询电话为 0756-7626272、0756-7626296。"],
      sources: [onboarding(2, "学院与专业分组"), onboarding(3, "学院分组续表"), enrollment]
    }
  ];

  const campusGallery = source("学校官网 · 校园风光", "https://www.zcst.edu.cn/xyfg_4603/list.htm", "学校官网 · 校园建筑与风光");
  const jwSystem = source("教务管理系统", "https://jw.zcst.edu.cn/", "官方课表与选课入口");
  const logistics = source("学校后勤处", "https://hq.zcst.edu.cn/", "校园后勤服务");

  const locations = [
    {
      id: "east-gate", relatedLocationId: "东门", name: "东门", category: "核心地标",
      aliases: ["东门", "正门", "校门", "学校大门", "安基东路"],
      summary: "东门位于珠海市金湾区三灶镇安基东路 8 号，是校园东侧主入口，向西沿东门大道直通东门地球仪广场与中心教学区。",
      details: ["可从珠海站乘城轨至三灶东站，或乘 207、504 路公交至珠海科技学院站到达。", "线路班次、迎新接驳与门禁进出要求以学校官方及学院通知为准。"],
      sources: [onboarding(11, "到校路线"), onboarding(12, "市区路线")]
    },
    {
      id: "east-globe", relatedLocationId: "东门地球仪", name: "东门地球仪", category: "核心地标",
      aliases: ["地球仪", "东门地球仪", "地球仪广场"],
      summary: "东门地球仪位于东门主入口中轴广场，正对东门大道，是新生入校报到的标志性打卡与汇合地标。",
      details: ["新生报到须携带录取通知书及同底版 1 寸、2 寸免冠白底彩照各 4 张。"],
      sources: [campusGallery, onboarding(1, "录取通知书"), onboarding(9, "照片规格")]
    },
    {
      id: "welcome-plaza", relatedLocationId: "迎新报到服务区", name: "迎新报到服务区", category: "迎新报到",
      aliases: ["迎新报到服务区", "迎新点", "报到点", "迎新服务棚", "迎新广场", "迎新演示点"],
      summary: "迎新报到服务区位于东门大道北侧广场旁，靠近东门地球仪，用于引导新生了解集中报到与各学院手续安排。",
      details: ["2026 级普通本科新生集中报到为 8 月 22 日至 23 日（办理时段 08:30–18:30 / 18:00）；专升本为 8 月 26 日。", "具体各学院现场报到点位、绿色通道及临时调整以学校官方及学院通知为准。"],
      sources: [onboarding(1, "报到时间"), onboarding(11, "现场办理时段"), source("学校 2026 级迎新报道", schoolNews, "学校官网")]
    },
    {
      id: "library", relatedLocationId: "图书馆", name: "图书馆", category: "核心地标",
      aliases: ["图书馆", "校图书馆", "自习室", "借书", "荷花池"],
      summary: "图书馆位于校园中心区东侧、博文楼以东，主体为地上 8 层红砖与玻璃幕墙中庭结构，前设大台阶与荷花池景观。",
      details: ["开馆时间、借阅权限、自习座位预约及馆内服务以学校官方及图书馆通知为准。"],
      sources: [campusGallery]
    },
    {
      id: "mingde", relatedLocationId: "明德楼", name: "明德楼", category: "教学科研",
      aliases: ["明德楼", "一教", "第一教学楼"],
      summary: "明德楼（第一教学楼）位于天鹅湖东南部临湖教学带，紧邻至善楼与博文楼，是核心公共及专业教学楼之一。",
      details: ["个人上课教室可在教务系统「选课 → 学生课表查询」核对，具体安排以学校官方及学院通知为准。"],
      sources: [campusGallery, jwSystem]
    },
    {
      id: "bowen", relatedLocationId: "博文楼", name: "博文楼", category: "教学科研",
      aliases: ["博文楼", "二教", "第二教学楼", "钟楼"],
      summary: "博文楼（第二教学楼）坐落于天鹅湖东岸、图书馆西侧，带有标志性红砖钟楼与临湖开放外廊。",
      details: ["具体上课教室及楼层分布以教务系统个人课表及学校官方、学院通知为准。"],
      sources: [campusGallery, jwSystem]
    },
    {
      id: "zhishan", relatedLocationId: "至善楼", name: "至善楼", category: "教学科研",
      aliases: ["至善楼", "三教", "第三教学楼"],
      summary: "至善楼（第三教学楼）位于校园东侧主干道旁，毗邻明德楼与东门大道，外立面以浅色列柱外廊与红砖框架为特征。",
      details: ["具体教学使用及课表教室分配以教务系统及学校官方、学院通知为准。"],
      sources: [campusGallery, jwSystem]
    },
    {
      id: "lab-building", relatedLocationId: "实验楼", name: "实验楼", category: "教学科研",
      aliases: ["实验楼", "实验室", "实训楼"],
      summary: "实验楼位于图书馆北侧，主要承担各学院专业实验与实训教学任务。",
      details: ["实验排课与实验室安全准入要求以教务处及所属学院官方通知为准。"],
      sources: [campusGallery, jwSystem]
    },
    {
      id: "guoxue", relatedLocationId: "国学院", name: "国学院", category: "教学科研",
      aliases: ["国学院", "国学院教学楼", "国学院办公楼"],
      summary: "国学院建筑群位于校园西侧沿水片区，采用岭南红砖与青灰瓦传统坡檐风貌，邻近国学院景观阁。",
      details: ["具体教学及文化活动开放时段以学校官方及学院通知为准。"],
      sources: [campusGallery]
    },
    {
      id: "guoxue-pavilion", relatedLocationId: "国学院景观阁", name: "国学院景观阁", category: "核心地标",
      aliases: ["国学院景观阁", "景观阁", "七层阁", "阁楼"],
      summary: "国学院景观阁位于国学院湖畔，为七层叠出檐与环廊护栏传统阁楼，是校园西侧临湖标志性景点。",
      details: ["是否开放登阁及参观管理要求以学校官方及现场提示为准。"],
      sources: [campusGallery]
    },
    {
      id: "art-building", relatedLocationId: "艺术楼", name: "艺术楼", category: "教学科研",
      aliases: ["艺术楼", "美术楼", "音乐楼", "设计楼"],
      summary: "艺术楼位于校园西南翼，靠近兰园宿舍区与体育场片区，服务于美术设计与建筑学院、音乐舞蹈学院等专业教学。",
      details: ["画室、琴房使用及课程安排以学校官方及所属学院通知为准。"],
      sources: [campusGallery, jwSystem]
    },
    {
      id: "canteen-1", relatedLocationId: "第一饭堂", name: "第一饭堂", category: "餐饮运动",
      aliases: ["第一饭堂", "一饭", "第一食堂"],
      summary: "第一饭堂位于校园西南部，紧邻兰园宿舍区与五环体育馆，门口设宽挑白色斜柱雨棚。",
      details: ["各窗口营业时间与供餐安排以学校官方及后勤处通知为准。"],
      sources: [logistics]
    },
    {
      id: "shanxiangyuan", relatedLocationId: "膳香园（新饭）", name: "膳香园（新饭）", category: "餐饮运动",
      aliases: ["膳香园", "新饭", "膳香园食堂", "知味园"],
      summary: "膳香园（新饭）位于校园北区东侧，采用挑檐柱廊与玻璃幕墙设计，是学校官网校园风光展示的餐厅之一。",
      details: ["具体营业时段与窗口分布以学校官方及后勤处通知为准。"],
      sources: [campusGallery, logistics]
    },
    {
      id: "gym", relatedLocationId: "五环体育馆", name: "五环体育馆", category: "餐饮运动",
      aliases: ["五环体育馆", "体育馆", "篮球馆", "体育场", "田径场", "运动场"],
      summary: "五环体育馆位于校园西南侧，紧邻主田径场与室外球场，外立面饰有奥运五环徽标与宽悬挑金属屋盖。",
      details: ["2026 级军训初定 8 月 27 日至 9 月 12 日；体育课在教务系统「板块课」选课。", "场馆开放时间、预约规则及军训分队地点以学校官方及学院通知为准。"],
      sources: [campusGallery, onboarding(4, "军训初定日期"), elective("体育板块课")]
    },
    {
      id: "meiyuan-dorm", relatedLocationId: "梅园宿舍区", name: "梅园宿舍区", category: "宿舍生活",
      aliases: ["梅园", "梅园宿舍", "梅园宿舍区", "梅一", "梅二", "梅三", "梅四", "梅五"],
      summary: "梅园宿舍区位于校园中北部、天鹅湖西侧，包含梅一至梅五等多栋学生宿舍，周边配有硬化院落与快递服务设施。",
      details: ["2026 级普通本科《入学须知》列明空调四人间（3000 元/学年，水电费另计），床铺规格 1.9 米 × 0.9 米。", "具体分配楼栋与自选宿舍时间以“珠科学声”、学校官方及学院通知为准。"],
      sources: [onboarding(1, "住宿费及房型"), onboarding(3, "自选宿舍"), onboarding(7, "床铺规格")]
    },
    {
      id: "lanyuan-dorm", relatedLocationId: "兰园宿舍区", name: "兰园宿舍区", category: "宿舍生活",
      aliases: ["兰园", "兰园宿舍", "兰园宿舍区", "兰园1栋", "兰园2栋", "兰园3栋", "兰园4栋", "兰园5栋"],
      summary: "兰园宿舍区位于校园西南部，毗邻第一饭堂与五环体育馆，包含兰园 1–5 栋等宿舍楼。",
      details: ["已完成线上报到并选定床位的新生可按指引前往对应宿舍楼办理入住；未提前选宿舍可于迎新现场按学校安排办理。", "具体楼栋分配与入住细则以学校官方及学院通知为准。"],
      sources: [onboarding(2, "线上报到与入住"), onboarding(4, "现场安排")]
    }
  ];

  const data = { guide, enrollment, schoolNews, departments, entries, locations };
  if (typeof module === "object" && module.exports) module.exports = data;
  else root.ZhuxiaokeKnowledge = data;
})(globalThis);

