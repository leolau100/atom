// 我的所有产品 / 项目
// hidden: true 的条目保留数据但不在前台展示，便于随时恢复
export const products = [
  {
    name: 'NiceWeChatFile',
    type: '在线工具',
    icon: 'markdown',
    tagline: '微信公众号 Markdown 编辑器',
    description:
      '写完 Markdown 一键生成微信兼容的内联样式 HTML，直接粘贴到公众号。内置 64 款主题，支持顶部/底部品牌模版，本地自动保存，亦可作 Chrome 插件使用。',
    url: 'https://hackertodo.com/md',
    github: 'https://github.com/leolau100/WeChatFile',
    tags: ['Vue3', 'Vite', 'Markdown', 'Chrome 插件'],
    status: '已上线',
    published: '2026-06-23',
  },
  {
    name: '未来技术观察',
    type: '微信公众号',
    icon: 'wechat',
    tagline: '前沿技术观察',
    description:
      '聚焦 AI、开源、物联网与工控领域的一线技术观察与项目盘点，持续沉淀可检索、可落地的一手资料。',
    url: 'https://hackertodo.com/mp/',
    community: 'IOT',
    github: '',
    tags: ['微信公众号', '技术观察', '开源项目盘点'],
    status: '已上线',
    published: '2026-08-22',
  },
  {
    name: '躲躲拳拳',
    type: '微信小游戏',
    icon: 'gamepad',
    tagline: '反应力挑战',
    description:
      '看准红靶预警方向，向反方向点按即可闪避重拳。三档难度越打越快，积分里程碑、复活卡续命、好友排行，看你能坚持多少秒。',
    url: 'https://mp.weixin.qq.com/s/bP5LUB_1NZv8WawRYTF3Jw',
    community: 'GAME',
    github: '',
    tags: ['微信小游戏', 'Canvas', '反应力'],
    status: '已上线',
    published: '2026-12-17',
  },
  {
    name: 'Happy English',
    type: '在线工具',
    tagline: '英语学习应用',
    description:
      '面向英语学习者的前后端分离应用，帮助更高效地积累与练习英语内容。',
    url: 'https://hackertodo.com/happy',
    github: '',
    tags: ['Web 应用', '前后端分离'],
    status: '已上线',
    published: '2026-06-29',
    hidden: true,
  },
  {
    name: 'IoT',
    type: '文档站',
    tagline: '物联网技术文档中心',
    description:
      '围绕开源物联网平台、工业总线协议与工控工具链的实战技术文档站，持续沉淀可检索、可落地的一手资料。',
    url: 'https://hackertodo.com/iot/',
    github: '',
    tags: ['Vue3', 'Vite', '文档站', 'IoT'],
    status: '进行中',
    published: '2026-09-13',
    hidden: true,
  },
]

// 产品 / 开发原则（参考 t9t.io 的透明创业实验理念，结合个人风格）
export const principles = [
  { no: 1, title: '从我的问题出发', desc: '只做我自己在用的东西，先解决自己的痛点，再谈分享。' },
  { no: 2, title: '小而美', desc: '每个产品专注解决一个问题，不堆砌功能，保持简单可用。' },
  { no: 3, title: '完整交付', desc: '上线即有完整形态：能用、好看、部署稳定，而非半成品 Demo。' },
  { no: 4, title: '开放共建', desc: '代码开源，和用户的反馈一起把产品打磨得更好。' },
  { no: 5, title: '可持续', desc: '低维护成本，让产品活得久一点，而不是昙花一现。' },
  { no: 6, title: '持续记录', desc: '把开发过程、思路与踩坑公开，既是对自己的复盘，也给他人参考。' },
]

// 关于 / 联系方式
export const about = {
  name: 'DoublePoint',
  slogan: 'Build something we like and want.',
  bio: '独立开发者，喜欢把日常里的小麻烦做成顺手的小工具。这里汇总了我做过的产品与实验。',
  email: 'leolau100@gmail.com',
  github: 'https://github.com/leolau100',
  wechatQr: '/wechat-qr.png',
  wechatTip: '微信扫码，加我好友',
}

// 支持 / 赞助（请我喝杯咖啡）
export const coffee = {
  title: '支持我',
  desc: '如果这些小工具对你有帮助，欢迎请我喝杯咖啡 ☕。你的支持，是我持续打磨和更新的动力。',
  methods: [
    { label: '微信支付', img: '/coffee-wechat.jpg' },
  ],
}

// 博客 / 动态
export const posts = [
  {
    date: '2026-12-25',
    title: '微信小游戏「躲躲拳拳」上线',
    excerpt: '看准红靶预警方向，向反方向点按即可闪避重拳。三档难度越打越快，支持积分里程碑、复活卡续命与好友排行。',
    url: 'https://mp.weixin.qq.com/s/bP5LUB_1NZv8WawRYTF3Jw',
  },
  {
    date: '2026-09-01',
    title: '「未来技术观察」公众号开通',
    excerpt: '聚焦 AI、开源、物联网与工控领域，持续更新一线技术观察与开源项目盘点。',
  },
  {
    date: '2026-08-21',
    title: '作品集导航站上线',
    excerpt: '把 NiceWeChatFile、Happy English 等产品汇总到一个入口，方便查阅与分享。',
  },
  {
    date: '2026-08-20',
    title: 'NiceWeChatFile 列表样式修复',
    excerpt: '修复 Markdown 无序/有序列表在微信里回退到默认 17px 的问题，内联字体样式已补全。',
  },
  {
    date: '2026-08-19',
    title: 'Happy English 持续迭代',
    excerpt: '英语学习应用保持每周小步快跑，优化练习与复习体验。',
  },
]
