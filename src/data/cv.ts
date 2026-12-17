/**
 * Structured Curriculum Vitae data (`/cv/` and `/en/cv/`).
 *
 * Strictly reflects verifiable public facts from the site's pages, thesis
 * records, and published project write-ups (no fabricated company names,
 * unverified metrics, or confidential information).
 */

import { CONTACT_EMAIL, PROFILE, REPO, SITE } from '../config';

export interface CvEducation {
  schoolZh: string;
  schoolEn: string;
  degreeZh: string;
  degreeEn: string;
  period: string;
  detailZh?: string;
  detailEn?: string;
}

export interface CvExperience {
  roleZh: string;
  roleEn: string;
  periodZh: string;
  periodEn: string;
  summaryZh: string;
  summaryEn: string;
  highlightsZh: readonly string[];
  highlightsEn: readonly string[];
}

export interface CvDomain {
  titleZh: string;
  titleEn: string;
  summaryZh: string;
  summaryEn: string;
  items: readonly string[];
}

export interface CvOpenSource {
  name: string;
  url: string;
  descZh: string;
  descEn: string;
}

export const CV = {
  updated: '2026-12',
  headlineZh: PROFILE.role,
  headlineEn: PROFILE.roleEn ?? 'Robotics Motion Control & Embodied Intelligence',
  summaryZh: PROFILE.lead,
  summaryEn:
    'Robotics engineer and researcher focusing on the full manipulation stack—from robot modeling and calibration, kinematics and motion planning, bimanual and compliant force control, to safety-guarded VLA execution and autonomous task & motion planning.',
  locationZh: '广东 · 深圳',
  locationEn: 'Shenzhen, Guangdong, China',
  email: CONTACT_EMAIL,
  github: SITE.author.url ?? 'https://github.com/JiangShangJiu',
  site: SITE.url,
  siteRepo: REPO.url,

  education: [
    {
      schoolZh: '广东工业大学',
      schoolEn: 'Guangdong University of Technology',
      degreeZh: '硕士研究生',
      degreeEn: 'M.Eng. (Master of Engineering)',
      period: '2021 – 2024',
      detailZh: '硕士学位论文：基于能量罐的机械臂柔顺控制（2024.05 答辩，Franka Panda 实机验证）',
      detailEn:
        'Thesis: Energy-Tank-Based Compliant Control for Robotic Manipulators (Defended May 2024, validated on 7-DOF Franka Panda)',
    },
  ] satisfies CvEducation[],

  experience: [
    {
      roleZh: '机械臂与多机器人运动规划工程实践',
      roleEn: 'Manipulator & Multi-Robot Motion Planning Engineer',
      periodZh: '第二份工作',
      periodEn: 'Second Role',
      summaryZh:
        '负责机械臂与多机器人系统的运动规划研发：采样式路径规划、轨迹优化与时间最优路径参数化（TOPP-RA / Ruckig），并完成仿真与真机执行验证。',
      summaryEn:
        'Developed sampling-based motion planning, trajectory optimization, and time-optimal path parameterization (TOPP-RA / Ruckig) pipelines for single-arm and multi-robot systems with simulation and real-robot execution verification.',
      highlightsZh: [
        '采样式路径规划（RRT*）与碰撞约束处理',
        '轨迹平滑、速度/加速度/加加速度约束与时间参数化',
        '多机器人协同规划与真机执行验证',
      ],
      highlightsEn: [
        'Sampling-based planning (RRT*) with collision & joint-limit constraints',
        'Trajectory smoothing and kinodynamic time parameterization',
        'Multi-robot planning and real-robot execution verification',
      ],
    },
    {
      roleZh: 'VLA 真机操作验证与问题定位',
      roleEn: 'VLA Real-Robot Manipulation & Deployment',
      periodZh: '第一份工作',
      periodEn: 'First Role',
      summaryZh:
        '围绕视觉-语言-动作（VLA）与模仿学习策略开展真机部署推理、长序列操作验证及推理-执行链路故障定位。',
      summaryEn:
        'Worked on real-robot deployment, inference evaluation, and failure diagnosis for Vision-Language-Action (VLA) and imitation learning policies (ACT / Diffusion Policy).',
      highlightsZh: [
        'VLA 策略推理部署与真机闭环验证',
        '动作分块衔接、延时与异常执行故障定位',
        '模仿学习数据链路与长文原理归纳',
      ],
      highlightsEn: [
        'Real-robot VLA policy inference and closed-loop evaluation',
        'Root-cause analysis across action chunking, latency, and execution failures',
        'Imitation learning data pipelines and architectural benchmarks',
      ],
    },
  ] satisfies CvExperience[],

  domains: [
    {
      titleZh: '机器人建模、标定与状态估计',
      titleEn: 'Modeling, Calibration & State Estimation',
      summaryZh: '从符号动力学推导到激励轨迹优化、基参数辨识与激光跟踪标定建模。',
      summaryEn:
        'Symbolic modeling, excitation optimization, base-parameter identification, and kinematic/compliance calibration.',
      items: [
        'DH / MDH / PoE 建模',
        '动力学参数辨识与物理可行惯性恢复',
        '几何与关节柔顺绝对精度标定',
        'KF / EKF / ESKF 状态估计',
      ],
    },
    {
      titleZh: '运动学、轨迹生成与约束控制',
      titleEn: 'Kinematics, Planning & Constrained Control',
      summaryZh: '兼顾运动学解析分支、数值奇异鲁棒性、无源稳定力控与双臂全身约束求解。',
      summaryEn:
        'Closed-form & numerical IK, kinodynamic trajectory generation, passivity-based force control, and dual-arm QP/HQP.',
      items: [
        '闭式与阻尼数值逆运动学',
        'RRT 家族 / TOPP-RA / Ruckig / MAPF',
        '障碍函数能量罐变阻抗与力位混合控制',
        '双臂相对约束 QP / 分层 HQP / 17-DOF 全身控制',
      ],
    },
    {
      titleZh: '具身智能、安全执行与实时系统',
      titleEn: 'Embodied AI, Safe Execution & Real-Time Systems',
      summaryZh:
        '覆盖 VLA 策略部署、无真值安全护栏执行桥接、PDDLStream TAMP 与硬实时控制基础设施。',
      summaryEn:
        'VLA deployment, safety-guarded action-chunk bridges, PDDLStream TAMP, and hard real-time control infrastructure.',
      items: [
        'PDDLStream TAMP 与受限 DSL 技能生成',
        'VLA 动作块校验与无真值流式安全护栏',
        'PREEMPT_RT / EtherCAT / CiA402 / ROS 2',
        'C++ 并发与无锁编程 · Python · MuJoCo',
      ],
    },
  ] satisfies CvDomain[],

  selectedProjectSlugs: [
    'embodied-agent',
    'energy-tank-compliant-control',
    'robot-model',
    'inverse-kinematics',
    'dual-arm-constraints',
  ] as const,

  openSource: [
    {
      name: 'EmbodiedAgent',
      url: 'https://github.com/JiangShangJiu/EmbodiedAgent',
      descZh:
        '双臂自主技能生成（DSL v2 + L0–L3 验证）与 17-DOF 移动双臂统一 TAMP 系统（124 项测试）。',
      descEn:
        'Autonomous bimanual skill synthesis (DSL v2 + L0–L3) & unified 17-DOF mobile dual-arm TAMP (124 automated tests).',
    },
    {
      name: 'robot_model',
      url: 'https://github.com/JiangShangJiu/robot_model',
      descZh: '可复用机械臂符号动力学建模、激励轨迹筛选、基参数辨识与物理可行惯性恢复库。',
      descEn:
        'Reusable symbolic robot dynamics modeling, excitation trajectory screening, base-parameter ID, and inertia recovery.',
    },
    {
      name: 'ik',
      url: 'https://github.com/JiangShangJiu/ik',
      descZh: 'UR5e / Lite 6 / iiwa 14 / Franka Panda 闭式与数值逆运动学求解器及可复现可视化基准。',
      descEn:
        'Closed-form and numerical IK solvers across UR5e, Lite 6, iiwa 14, and Panda with reproducible validation.',
    },
    {
      name: 'jiangshangjiu.github.io (Simulations)',
      url: 'https://github.com/JiangShangJiu/jiangshangjiu.github.io/tree/main/scripts',
      descZh:
        '双臂 QP/HQP 对照、绝对精度标定、接触力控消融与 VLA 执行护栏的可复现 MuJoCo 实验脚本。',
      descEn:
        'Reproducible MuJoCo scripts for dual-arm QP/HQP, accuracy calibration, contact failure replay, and VLA execution bridge.',
    },
  ] satisfies CvOpenSource[],
};
