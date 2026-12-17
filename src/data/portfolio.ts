/**
 * Portfolio architecture map & selected articles metadata.
 *
 * Used by both the Chinese homepage (`/`) and English homepage (`/en/`).
 */

export interface ArchitectureNode {
  labelZh: string;
  labelEn: string;
  /** Project slug under `src/content/projects/<slug>.md`, or undefined for conceptual capability tags. */
  slug?: string;
  noteZh?: string;
  noteEn?: string;
}

export interface ArchitectureLayer {
  level: number;
  titleZh: string;
  titleEn: string;
  subtitleZh: string;
  subtitleEn: string;
  items: readonly ArchitectureNode[];
}

export const TECH_ARCHITECTURE_LAYERS: readonly ArchitectureLayer[] = [
  {
    level: 5,
    titleZh: '第五层：自主决策与任务规划',
    titleEn: 'Layer 5: Autonomous Decision & Task Planning',
    subtitleZh: '符号诊断、受限技能合成、多级物理校验与移动双臂统一 TAMP',
    subtitleEn: 'Symbolic gap diagnosis, DSL skill synthesis, L0–L3 verification, and mobile TAMP',
    items: [
      {
        labelZh: 'EmbodiedAgent',
        labelEn: 'EmbodiedAgent',
        slug: 'embodied-agent',
        noteZh: '旗舰系统项目',
        noteEn: 'Flagship System',
      },
      {
        labelZh: 'Task and Motion Planning',
        labelEn: 'Task and Motion Planning',
        noteZh: 'PDDLStream + 时空采样',
        noteEn: 'PDDLStream + Spatiotemporal Samplers',
      },
      {
        labelZh: 'Autonomous Skill Generation',
        labelEn: 'Autonomous Skill Generation',
        noteZh: '受限 DSL v2 + SPRT 筛选',
        noteEn: 'Constrained DSL v2 + SPRT',
      },
    ],
  },
  {
    level: 4,
    titleZh: '第四层：智能策略与可靠执行',
    titleEn: 'Layer 4: Intelligent Policy & Reliable Execution',
    subtitleZh: '视觉-语言-动作策略真机落地、动作块校验与无真值先验执行护栏',
    subtitleEn: 'Real-robot VLA deployment and oracle-free guarded execution bridge',
    items: [
      {
        labelZh: 'VLA 机器人操作',
        labelEn: 'VLA Robot Manipulation',
        slug: 'vla-robot-operation',
      },
      {
        labelZh: 'VLA 桥接执行层',
        labelEn: 'VLA-to-Servo Execution Bridge',
        slug: 'vla-control-bridge',
      },
    ],
  },
  {
    level: 3,
    titleZh: '第三层：运动规划与运动学',
    titleEn: 'Layer 3: Motion Planning & Kinematics',
    subtitleZh: '采样式规划、平滑与时间参数化，以及闭式/数值逆运动学求解',
    subtitleEn: 'Sampling-based planning, time parameterization, and closed-form / numerical IK',
    items: [
      {
        labelZh: '机械臂运动规划',
        labelEn: 'Manipulator Motion Planning',
        slug: 'motion-planning',
      },
      {
        labelZh: '机械臂逆运动学',
        labelEn: 'Manipulator Inverse Kinematics',
        slug: 'inverse-kinematics',
      },
    ],
  },
  {
    level: 2,
    titleZh: '第二层：协同控制与物理交互',
    titleEn: 'Layer 2: Cooperative Control & Physical Interaction',
    subtitleZh: '双臂约束 QP/HQP、障碍函数能量罐无源柔顺控制与接触失稳归因',
    subtitleEn:
      'Dual-arm constrained QP/HQP, energy-tank passivity control, and contact failure replay',
    items: [
      {
        labelZh: '双臂协同与全身约束控制',
        labelEn: 'Dual-Arm Constrained QP / HQP',
        slug: 'dual-arm-constraints',
      },
      {
        labelZh: '基于能量罐的柔顺控制',
        labelEn: 'Energy-Tank Compliant Control',
        slug: 'energy-tank-compliant-control',
      },
      {
        labelZh: '接触与力控失败案例分析',
        labelEn: 'Contact & Force-Control Failure Replay',
        slug: 'contact-failure-replay',
      },
    ],
  },
  {
    level: 1,
    titleZh: '第一层：机器人建模与精度保障',
    titleEn: 'Layer 1: Robot Modeling & Accuracy Assurance',
    subtitleZh: '动力学参数辨识与物理可行惯性恢复、几何及柔顺误差标定',
    subtitleEn:
      'Dynamic parameter identification, inertia recovery, and geometric/compliance calibration',
    items: [
      {
        labelZh: '机器人动力学建模与参数辨识',
        labelEn: 'Robot Dynamics & Parameter Identification',
        slug: 'robot-model',
      },
      {
        labelZh: '机械臂绝对精度标定',
        labelEn: 'Absolute Accuracy Calibration',
        slug: 'absolute-accuracy-calibration',
      },
    ],
  },
] as const;

export interface SelectedArticleMeta {
  slug: string;
  tagZh: string;
  tagEn: string;
  titleEn: string;
  summaryEn: string;
}

export const SELECTED_ARTICLES: readonly SelectedArticleMeta[] = [
  {
    slug: '机械臂动力学',
    tagZh: '动力学 · 参数辨识',
    tagEn: 'Dynamics & Identification',
    titleEn: 'Manipulator Dynamics: From Lagrangian Equations to Parameter Identification',
    summaryEn:
      'Derives M(q), C(q,qdot), g(q) on a planar 2R arm, O(n) recursive Newton-Euler dynamics, base-parameter regressors, and excitation trajectory design.',
  },
  {
    slug: '逆运动学原理',
    tagZh: '运动学 · 数值优化',
    tagEn: 'Kinematics & Solvers',
    titleEn: 'Inverse Kinematics: Spherical-Wrist Closed-Form Solutions and Numerical Basins',
    summaryEn:
      'Step-by-step algebraic derivation of 8-branch 6R closed-form IK, numerical DLS convergence basins, and reproducible solver comparisons.',
  },
  {
    slug: 'TOPP-RA-原理解析',
    tagZh: '轨迹生成 · 最优控制',
    tagEn: 'Trajectory Generation',
    titleEn: 'TOPP-RA: Time-Optimal Path Parameterization via Reachability Analysis',
    summaryEn:
      'Path projection, squared-velocity discretization, backward controllable sets, and forward greedy extraction under kinematic and torque bounds.',
  },
  {
    slug: '阻抗-导纳-柔顺与MIT控制的区别',
    tagZh: '力控 · 交互动力学',
    tagEn: 'Interaction & Force Control',
    titleEn: 'Impedance, Admittance, Compliance, and MIT Actuator Control',
    summaryEn:
      'Task-space interaction dynamics, impedance–admittance duality, contact stability boundaries, and quasi-direct-drive actuator architecture.',
  },
  {
    slug: '双臂QP协同控制',
    tagZh: '双臂协同 · QP/HQP',
    tagEn: 'Bimanual QP Control',
    titleEn: 'Dual-Arm QP Control: Task Priority, Closed-Chain Constraints, and Internal Force',
    summaryEn:
      'Unified velocity- and torque-level QP/HQP formulations, trade-offs between weights, hard constraints, and slack variables, plus 1 kHz solver considerations.',
  },
  {
    slug: 'Pi系列VLA原理解析',
    tagZh: '具身智能 · VLA',
    tagEn: 'Embodied AI & VLA',
    titleEn: 'The π VLA Family: Flow-Matching Action Experts from π0 to π0.7',
    summaryEn:
      'Technical analysis of Physical Intelligence’s π0, π0.5, π*0.6 (RECAP), and π0.7: hierarchical reasoning, advantage-conditioned RL, and multimodal prompting.',
  },
] as const;
