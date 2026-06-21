const { DEFAULT_API_BASE, getApiBase, setApiBase } = require("../../utils/config");
const { requestJson } = require("../../utils/request");

const BIKE_TYPES = ["公路车", "山地车", "Gravel", "通勤车", "室内骑行台"];
const GOALS = ["舒适和长距离", "竞速效率", "通勤实用", "恢复训练", "综合平衡"];
const DISCOMFORT_OPTIONS = ["前膝不适", "后膝不适", "腰背不适", "颈肩紧张", "手麻", "脚麻", "坐垫痛"];

Page({
  data: {
    apiBase: "",
    apiBaseInput: "",
    apiStatus: "checking",
    apiStatusLabel: "API 检查中",
    apiStatusDetail: "正在连接后端服务",
    bikeTypes: BIKE_TYPES,
    goals: GOALS,
    discomfortOptions: DISCOMFORT_OPTIONS,
    bikeTypeIndex: 0,
    goalIndex: 0,
    context: {
      bike_type: BIKE_TYPES[0],
      goal: GOALS[0],
      ride_frequency: "每周 2-3 次，每次 1-2 小时",
      discomfort: ["腰背不适"],
      recent_changes: "",
      notes: ""
    },
    discomfortMap: {
      "腰背不适": true
    },
    samples: [],
    sampleLabels: [],
    selectedSampleIndex: 0,
    selectedSample: null,
    selectedSampleLabel: "",
    isAnalyzing: false,
    isReporting: false,
    result: null,
    report: null,
    error: ""
  },

  onLoad() {
    const apiBase = getApiBase();
    this.setData({
      apiBase,
      apiBaseInput: apiBase
    });
    this.bootstrap();
  },

  async bootstrap() {
    await this.checkApi();
    if (this.data.apiStatus === "online") {
      await this.loadSamples();
    }
  },

  async checkApi() {
    const apiBase = this.data.apiBase || getApiBase();
    if (!apiBase || apiBase === DEFAULT_API_BASE) {
      this.setStatus("offline", "请先配置 HTTPS 后端", "真机访问需要公网 HTTPS 域名");
      return;
    }

    this.setStatus("checking", "API 检查中", "正在连接后端服务");
    try {
      await requestJson({
        url: `${apiBase}/health`,
        timeout: 15000
      });
      this.setStatus("online", "API 在线", "后端服务连接正常");
    } catch (error) {
      this.setStatus("offline", "API 离线", error.message);
    }
  },

  async loadSamples() {
    try {
      const samples = await requestJson({
        url: `${this.data.apiBase}/api/samples`,
        timeout: 15000
      });
      const sorted = (Array.isArray(samples) ? samples : []).sort(
        (a, b) => Number(Boolean(b.recommended)) - Number(Boolean(a.recommended))
      );
      const sampleLabels = sorted.map((sample) => {
        const prefix = sample.recommended ? "推荐 - " : "";
        return `${prefix}${sample.filename}`;
      });
      const selectedSampleIndex = sorted.length > 0 ? 0 : -1;
      this.setData({
        samples: sorted,
        sampleLabels,
        selectedSampleIndex,
        selectedSample: sorted[0] || null,
        selectedSampleLabel: sampleLabels[0] || ""
      });
    } catch (error) {
      this.setData({ error: `样例列表加载失败：${error.message}` });
    }
  },

  setStatus(apiStatus, apiStatusLabel, apiStatusDetail) {
    this.setData({
      apiStatus,
      apiStatusLabel,
      apiStatusDetail
    });
  },

  onApiBaseInput(event) {
    this.setData({ apiBaseInput: event.detail.value });
  },

  async saveApiBase() {
    const apiBase = setApiBase(this.data.apiBaseInput);
    this.setData({
      apiBase,
      result: null,
      report: null,
      samples: [],
      sampleLabels: [],
      selectedSample: null,
      selectedSampleLabel: "",
      error: ""
    });
    await this.bootstrap();
  },

  async resetApiBase() {
    const apiBase = setApiBase(DEFAULT_API_BASE);
    this.setData({
      apiBase,
      apiBaseInput: apiBase,
      result: null,
      report: null,
      error: ""
    });
    await this.bootstrap();
  },

  onBikeTypeChange(event) {
    const bikeTypeIndex = Number(event.detail.value);
    this.updateContext({ bike_type: BIKE_TYPES[bikeTypeIndex] }, { bikeTypeIndex });
  },

  onGoalChange(event) {
    const goalIndex = Number(event.detail.value);
    this.updateContext({ goal: GOALS[goalIndex] }, { goalIndex });
  },

  onRideFrequencyInput(event) {
    this.updateContext({ ride_frequency: event.detail.value });
  },

  onRecentChangesInput(event) {
    this.updateContext({ recent_changes: event.detail.value });
  },

  onNotesInput(event) {
    this.updateContext({ notes: event.detail.value });
  },

  toggleDiscomfort(event) {
    const value = event.currentTarget.dataset.value;
    const discomfort = [...this.data.context.discomfort];
    const index = discomfort.indexOf(value);
    if (index >= 0) {
      discomfort.splice(index, 1);
    } else {
      discomfort.push(value);
    }
    const discomfortMap = {};
    discomfort.forEach((item) => {
      discomfortMap[item] = true;
    });
    this.updateContext({ discomfort }, { discomfortMap });
  },

  updateContext(partialContext, extraData = {}) {
    this.setData({
      context: {
        ...this.data.context,
        ...partialContext
      },
      ...extraData
    });
  },

  onSampleChange(event) {
    const selectedSampleIndex = Number(event.detail.value);
    const selectedSample = this.data.samples[selectedSampleIndex] || null;
    this.setData({
      selectedSampleIndex,
      selectedSample,
      selectedSampleLabel: this.data.sampleLabels[selectedSampleIndex] || "",
      result: null,
      report: null,
      error: ""
    });
  },

  async analyzeSample() {
    if (!this.data.selectedSample) {
      this.setData({ error: "请先选择样例视频。" });
      return;
    }

    this.setData({
      isAnalyzing: true,
      error: "",
      result: null,
      report: null
    });

    try {
      const query = [
        `filename=${encodeURIComponent(this.data.selectedSample.filename)}`,
        `context=${encodeURIComponent(JSON.stringify(this.data.context))}`
      ].join("&");
      const result = await requestJson({
        url: `${this.data.apiBase}/api/analyze/sample?${query}`,
        method: "POST",
        timeout: 180000
      });
      this.setData({
        result: normalizeAnalysis(result)
      });
    } catch (error) {
      this.setData({ error: `样例分析失败：${error.message}` });
    } finally {
      this.setData({ isAnalyzing: false });
    }
  },

  async generateReport() {
    if (!this.data.result) {
      return;
    }

    this.setData({
      isReporting: true,
      error: ""
    });

    try {
      const analysis = stripAnalysisForReport(this.data.result);
      const report = await requestJson({
        url: `${this.data.apiBase}/api/report`,
        method: "POST",
        data: {
          analysis,
          context: this.data.context,
          geometry: null
        },
        timeout: 180000
      });
      this.setData({ report });
    } catch (error) {
      this.setData({ error: `报告生成失败：${error.message}` });
    } finally {
      this.setData({ isReporting: false });
    }
  }
});

function normalizeAnalysis(result) {
  const metrics = Array.isArray(result.metrics) ? result.metrics : [];
  return {
    ...result,
    metrics: metrics.map((metric) => ({
      ...metric,
      displayValue: `${Number(metric.value || 0).toFixed(1)}${metric.unit || "deg"}`
    })),
    recommendations: Array.isArray(result.recommendations) ? result.recommendations : [],
    context_summary: Array.isArray(result.context_summary) ? result.context_summary : [],
    quality_warnings: Array.isArray(result.quality_warnings) ? result.quality_warnings : [],
    angle_series: Array.isArray(result.angle_series) ? result.angle_series : []
  };
}

function stripAnalysisForReport(result) {
  return {
    filename: result.filename,
    score: result.score,
    summary: result.summary,
    context_summary: result.context_summary || [],
    metrics: (result.metrics || []).map((metric) => ({
      name: metric.name,
      value: metric.value,
      unit: metric.unit,
      status: metric.status,
      reference: metric.reference
    })),
    recommendations: result.recommendations || [],
    capture_type: result.capture_type || "video",
    quality_level: result.quality_level || "weak",
    quality_label: result.quality_label || "",
    quality_warnings: result.quality_warnings || [],
    sampled_frames: result.sampled_frames || 0,
    frames_analyzed: result.frames_analyzed || 0,
    valid_frame_ratio: result.valid_frame_ratio,
    duration_seconds: result.duration_seconds
  };
}
