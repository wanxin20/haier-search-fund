import { Skill, AgentTeam } from '../types/skills';

export const BUSINESS_SKILLS: Skill[] = [
  // Team 1: Sourcing & Screening Team
  {
    id: 'skill_industry_mapping',
    name: '产业图谱构建 (Industry Mapping)',
    description: '自动抓取并构建三级产业图谱（基于本地存储的行业研报）。',
    team: 'Sourcing & Screening',
    version: 'v1.4.2',
    rating: 4.8,
    downloads: '2.4k',
    isLocal: false,
    category: 'Sourcing'
  },
  {
    id: 'skill_bp_intelligence_parser',
    name: 'BP 智能解析 (BP Parser)',
    description: '使用 OCR 和 NLP 解析 PDF/PPT 格式的商业计划书，提取商业模式、融资额等元数据。',
    team: 'Sourcing & Screening',
    version: 'v2.1.0',
    rating: 4.9,
    downloads: '5.1k',
    isLocal: true,
    category: 'Sourcing'
  },
  {
    id: 'skill_target_scoring',
    name: '标的量化打分 (Target Scoring)',
    description: '根据“企业-技术-集团协同”模型，对标的进行量化打分。',
    team: 'Sourcing & Screening',
    version: 'v1.1.5',
    rating: 4.7,
    downloads: '1.8k',
    isLocal: false,
    category: 'Sourcing'
  },
  // Team 2: Execution & DD Team
  {
    id: 'skill_financial_ocr_validator',
    name: '财务报表校验 (Financial Validator)',
    description: '识别多格式财报，自动平衡校验，发现财务异常点。',
    team: 'Execution & DD',
    version: 'v1.8.0',
    rating: 4.9,
    downloads: '3.2k',
    isLocal: true,
    category: 'Execution'
  },
  {
    id: 'skill_valuation_modeling',
    name: '估值建模 (Valuation Modeling)',
    description: '自动化 DCF 和可比公司分析建模。',
    team: 'Execution & DD',
    version: 'v2.0.1',
    rating: 4.8,
    downloads: '4.5k',
    isLocal: false,
    category: 'Execution'
  },
  {
    id: 'skill_legal_clause_miner',
    name: '法律条款挖掘 (Legal Miner)',
    description: '从投资协议中提取关键条款（如对赌、优先清算权），对比标准范本。',
    team: 'Execution & DD',
    version: 'v1.2.4',
    rating: 4.6,
    downloads: '1.2k',
    isLocal: true,
    category: 'Execution'
  },
  // Team 3: Portfolio Management Team
  {
    id: 'skill_one_page_dashboard',
    name: 'OnePage 看板渲染 (Dashboard)',
    description: '实时整合多维数据，渲染 OnePage 看板。',
    team: 'Portfolio Management',
    version: 'v3.2.0',
    rating: 4.9,
    downloads: '8.4k',
    isLocal: false,
    category: 'Portfolio'
  },
  {
    id: 'skill_tax_accounting_qa',
    name: '税务会计咨询 (Tax QA)',
    description: '基于本地税务知识库，提供对话式辅助咨询。',
    team: 'Portfolio Management',
    version: 'v1.0.5',
    rating: 4.7,
    downloads: '2.1k',
    isLocal: false,
    category: 'Portfolio'
  },
  {
    id: 'skill_compliance_checker',
    name: '合规性核查 (Compliance Checker)',
    description: '自动化核查季度运营报告的合规性。',
    team: 'Portfolio Management',
    version: 'v1.3.2',
    rating: 4.5,
    downloads: '1.5k',
    isLocal: false,
    category: 'Portfolio'
  },
  // Team 4: Exit & Strategy Team
  {
    id: 'skill_exit_scenario_sim',
    name: '退出路径模拟 (Exit Sim)',
    description: '模拟 IPO、并购等不同退出路径的回报率。',
    team: 'Exit & Strategy',
    version: 'v1.5.0',
    rating: 4.8,
    downloads: '1.1k',
    isLocal: false,
    category: 'Exit'
  },
  {
    id: 'skill_market_signal_monitor',
    name: '市场信号监测 (Market Monitor)',
    description: '联网监测行业热点、同类企业融资动态。',
    team: 'Exit & Strategy',
    version: 'v2.2.1',
    rating: 4.7,
    downloads: '3.6k',
    isLocal: false,
    category: 'Exit'
  }
];

export const AGENT_TEAMS: AgentTeam[] = [
  {
    name: '扫描与筛选团队 (Sourcing & Screening Team)',
    description: '解决投前阶段海量信息的初筛与行业制图。',
    skills: BUSINESS_SKILLS.filter(s => s.team === 'Sourcing & Screening')
  },
  {
    name: '尽调与分析团队 (Execution & DD Team)',
    description: '深度挖掘标的价值，生成交易建议。',
    skills: BUSINESS_SKILLS.filter(s => s.team === 'Execution & DD')
  },
  {
    name: '投后运营团队 (Portfolio Management Team)',
    description: '监控已投项目健康度，辅助日常管理。',
    skills: BUSINESS_SKILLS.filter(s => s.team === 'Portfolio Management')
  },
  {
    name: '退出与战略团队 (Exit & Strategy Team)',
    description: '设计退出路径，捕捉市场窗口。',
    skills: BUSINESS_SKILLS.filter(s => s.team === 'Exit & Strategy')
  }
];
