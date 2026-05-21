"use client";

import {
  type CSSProperties,
  type ChangeEvent,
  type FormEvent,
  type MouseEvent,
  type PointerEvent,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

type AngleMetric = {
  name: string;
  value: number;
  unit: string;
  status: string;
  reference: string;
};

type Recommendation = {
  title: string;
  detail: string;
  severity: "info" | "warning" | "danger";
};

type AngleSample = {
  frame_index: number;
  timestamp: number;
  side: string;
  knee: number;
  hip: number;
  trunk: number;
  elbow: number;
};

type RiderContext = {
  bike_type: string;
  goal: string;
  ride_frequency: string;
  discomfort: string[];
  recent_changes: string;
  notes: string;
};

type AnalysisResponse = {
  filename: string;
  score: number;
  summary: string;
  context_summary: string[];
  metrics: AngleMetric[];
  recommendations: Recommendation[];
  capture_type: "video" | "image";
  quality_level: "excellent" | "usable" | "weak" | "failed" | "single_image";
  quality_label: string;
  quality_warnings: string[];
  sampled_frames: number;
  frames_analyzed: number;
  valid_frame_ratio: number | null;
  duration_seconds: number | null;
  preview_image: string | null;
  angle_series: AngleSample[];
  knee_raw_min: number | null;
  knee_raw_max: number | null;
  hip_raw_min: number | null;
  hip_raw_max: number | null;
};

type BikeGeometryEstimate = {
  wheelbase_cm: number | null;
  saddle_height_cm: number | null;
  saddle_setback_cm: number | null;
  handlebar_reach_cm: number | null;
  handlebar_drop_cm: number | null;
  scale_reference_cm: number | null;
  completed_points: string[];
  landmarks: Partial<Record<BikeLandmarkKey, BikeStructureKeypoint>>;
};

type GeometryValue = {
  label: string;
  value: number | null;
};

type BikeGeometryResult = {
  estimate: BikeGeometryEstimate;
  display: {
    wheelbase: GeometryValue;
    saddleHeight: GeometryValue;
    saddleSetback: GeometryValue;
    handlebarReach: GeometryValue;
    handlebarDrop: GeometryValue;
  };
};

type BikeStructureKeypoint = {
  x: number;
  y: number;
  confidence: number;
};

type BikeStructurePredictionResponse = {
  detection_count: number;
  selected: {
    box_confidence: number;
    mean_keypoint_confidence: number;
    score: number;
    bbox: number[];
    landmarks: Partial<Record<BikeLandmarkKey, BikeStructureKeypoint>>;
  } | null;
  warnings: string[];
};

type ReportSection = {
  title: string;
  body: string;
};

type FittingReportResponse = {
  title: string;
  executive_summary: string;
  sections: ReportSection[];
  recommendations: Recommendation[];
  agent_context: string[];
  limitations: string[];
};

type BikeStructureFeedbackResponse = {
  saved: boolean;
  sample_id: string;
  image_path: string;
  metadata_path: string;
};

type SampleVideo = {
  filename: string;
  label: string;
  recommended: boolean;
  notes: string;
  size_mb: number;
};

type ComparisonSource = "sample" | "upload";

type ComparisonResult = {
  before: AnalysisResponse;
  after: AnalysisResponse;
};

type BikeLandmarkKey =
  | "bottom_bracket"
  | "saddle_top"
  | "saddle_nose"
  | "handlebar_contact"
  | "front_axle"
  | "rear_axle";

type Point = {
  x: number;
  y: number;
  confidence?: number;
};

type LandmarkMap = Partial<Record<BikeLandmarkKey, Point>>;

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

const DISCOMFORT_OPTIONS = [
  "前膝不适",
  "后膝不适",
  "腰背不适",
  "颈肩紧张",
  "手麻",
  "脚麻",
  "坐垫痛",
];

const DEFAULT_CONTEXT: RiderContext = {
  bike_type: "公路车",
  goal: "舒适和长距离",
  ride_frequency: "每周 2-3 次，每次 1-2 小时",
  discomfort: ["腰背不适"],
  recent_changes: "",
  notes: "",
};

const BIKE_LANDMARKS: Array<{
  key: BikeLandmarkKey;
  label: string;
  shortLabel: string;
  color: string;
}> = [
  { key: "bottom_bracket", label: "五通中心", shortLabel: "五通", color: "#f97316" },
  { key: "saddle_top", label: "坐垫上沿", shortLabel: "坐垫", color: "#22c55e" },
  { key: "saddle_nose", label: "坐垫鼻端", shortLabel: "鼻端", color: "#84cc16" },
  { key: "handlebar_contact", label: "车把握持点", shortLabel: "车把", color: "#06b6d4" },
  { key: "front_axle", label: "前轮轴心", shortLabel: "前轴", color: "#8b5cf6" },
  { key: "rear_axle", label: "后轮轴心", shortLabel: "后轴", color: "#ec4899" },
];

const BIKE_STRUCTURE_PREFILL_MIN_CONFIDENCE = 0.5;

const BIKE_WHEELBASE_PRESETS_CM: Record<string, number> = {
  公路车: 100,
  Gravel: 103,
  山地车: 115,
  通勤车: 106,
  室内骑行台: 100,
};

type LandmarkStyle = CSSProperties & Record<"--landmark-color", string>;

const WORKFLOW_STEPS = [
  "API",
  "问卷",
  "影像分析",
  "车身标点",
  "综合报告",
];

export default function Home() {
  const [samples, setSamples] = useState<SampleVideo[]>([]);
  const [selectedSample, setSelectedSample] = useState("");
  const [beforeSource, setBeforeSource] = useState<ComparisonSource>("sample");
  const [afterSource, setAfterSource] = useState<ComparisonSource>("sample");
  const [beforeSample, setBeforeSample] = useState("");
  const [afterSample, setAfterSample] = useState("");
  const [beforeFile, setBeforeFile] = useState<File | null>(null);
  const [afterFile, setAfterFile] = useState<File | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [context, setContext] = useState<RiderContext>(DEFAULT_CONTEXT);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isComparing, setIsComparing] = useState(false);
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [error, setError] = useState("");

  useEffect(() => {
    async function bootstrap() {
      try {
        const [healthResponse, samplesResponse] = await Promise.all([
          fetch(`${API_BASE}/health`),
          fetch(`${API_BASE}/api/samples`),
        ]);
        setApiStatus(healthResponse.ok ? "online" : "offline");
        if (samplesResponse.ok) {
          const data = (await samplesResponse.json()) as SampleVideo[];
          const sortedSamples = [...data].sort((a, b) => Number(b.recommended) - Number(a.recommended));
          setSamples(sortedSamples);
          const recommended = sortedSamples.find((item) => item.recommended) ?? sortedSamples[0];
          setSelectedSample(recommended?.filename ?? "");
          setBeforeSample(recommended?.filename ?? "");
          setAfterSample(
            sortedSamples.find((item) => item.filename !== recommended?.filename)?.filename
              ?? recommended?.filename
              ?? "",
          );
        }
      } catch {
        setApiStatus("offline");
      }
    }

    bootstrap();
  }, []);

  const selectedSampleMeta = useMemo(
    () => samples.find((item) => item.filename === selectedSample),
    [samples, selectedSample],
  );
  const hasComparison = Boolean(comparison);
  const apiStatusLabel =
    apiStatus === "online" ? "API 在线" : apiStatus === "offline" ? "API 离线" : "API 检查中";
  const serviceStatusLabel =
    apiStatus === "online" ? "服务在线" : apiStatus === "offline" ? "后端未连接" : "正在检查";

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    setFile(event.target.files?.[0] ?? null);
    setError("");
  }

  function handleImageFileChange(event: ChangeEvent<HTMLInputElement>) {
    setImageFile(event.target.files?.[0] ?? null);
    setError("");
  }

  function handleComparisonFileChange(
    slot: "before" | "after",
    event: ChangeEvent<HTMLInputElement>,
  ) {
    const nextFile = event.target.files?.[0] ?? null;
    if (slot === "before") {
      setBeforeFile(nextFile);
    } else {
      setAfterFile(nextFile);
    }
    setError("");
    setComparison(null);
  }

  function updateContext<K extends keyof RiderContext>(key: K, value: RiderContext[K]) {
    setContext((current) => ({ ...current, [key]: value }));
  }

  function toggleDiscomfort(option: string) {
    setContext((current) => {
      const exists = current.discomfort.includes(option);
      return {
        ...current,
        discomfort: exists
          ? current.discomfort.filter((item) => item !== option)
          : [...current.discomfort, option],
      };
    });
  }

  async function analyzeUploadedVideo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError("请先选择一段侧面骑行视频。");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("context", JSON.stringify(context));
    await runAnalysis(`${API_BASE}/api/analyze`, {
      method: "POST",
      body: formData,
    });
  }

  async function analyzeUploadedImage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!imageFile) {
      setError("请先选择一张侧面骑行图片。");
      return;
    }

    const formData = new FormData();
    formData.append("file", imageFile);
    formData.append("context", JSON.stringify(context));
    await runAnalysis(`${API_BASE}/api/analyze/image`, {
      method: "POST",
      body: formData,
    });
  }

  async function analyzeSelectedSample() {
    if (!selectedSample) {
      setError("没有可用样例视频。");
      return;
    }

    const query = new URLSearchParams({
      filename: selectedSample,
      context: JSON.stringify(context),
    });

    await runAnalysis(`${API_BASE}/api/analyze/sample?${query.toString()}`, {
      method: "POST",
    });
  }

  async function analyzeComparison() {
    setIsComparing(true);
    setError("");
    setComparison(null);

    try {
      const [before, after] = await Promise.all([
        requestComparisonAnalysis("before"),
        requestComparisonAnalysis("after"),
      ]);
      setComparison({ before, after });
      setResult(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "对比分析失败，请稍后重试。");
    } finally {
      setIsComparing(false);
    }
  }

  async function requestComparisonAnalysis(slot: "before" | "after") {
    const source = slot === "before" ? beforeSource : afterSource;
    const sample = slot === "before" ? beforeSample : afterSample;
    const uploadFile = slot === "before" ? beforeFile : afterFile;
    const label = slot === "before" ? "调整前" : "调整后";

    if (source === "sample") {
      if (!sample) {
        throw new Error(`请先选择${label}样例视频。`);
      }
      const query = new URLSearchParams({
        filename: sample,
        context: JSON.stringify(context),
      });
      return fetchAnalysis(`${API_BASE}/api/analyze/sample?${query.toString()}`, {
        method: "POST",
      });
    }

    if (!uploadFile) {
      throw new Error(`请先选择${label}本地视频。`);
    }
    const formData = new FormData();
    formData.append("file", uploadFile);
    formData.append("context", JSON.stringify(context));
    return fetchAnalysis(`${API_BASE}/api/analyze`, {
      method: "POST",
      body: formData,
    });
  }

  async function runAnalysis(url: string, init: RequestInit) {
    setIsLoading(true);
    setError("");

    try {
      const data = await fetchAnalysis(url, init);
      setComparison(null);
      setResult(data);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "分析失败，请稍后重试。");
    } finally {
      setIsLoading(false);
    }
  }

  async function fetchAnalysis(url: string, init: RequestInit) {
    const response = await fetch(url, init);
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`分析失败：${response.status} ${detail}`);
    }
    return (await response.json()) as AnalysisResponse;
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <p className="eyebrow">RideFit AI</p>
          <h1>骑姿分析工作台</h1>
          <p>侧面视频姿态识别、车身几何标点和综合 fitting 报告集中在一个流程里。</p>
        </div>

        <div className={`status-pill ${apiStatus}`}>
          <span />
          {apiStatusLabel}
        </div>

        <WorkflowRail
          apiStatus={apiStatus}
          hasResult={Boolean(result || comparison)}
          isLoading={isLoading || isComparing}
        />

        <RiderQuestionnaire
          context={context}
          onChange={updateContext}
          onToggleDiscomfort={toggleDiscomfort}
        />

        <section className="control-panel comparison-control">
          <div className="panel-heading">
            <h2>前后对比</h2>
            <p>分别分析调整前和调整后视频，自动汇总分数、可信度和核心角度变化。</p>
          </div>

          <ComparisonInput
            file={beforeFile}
            label="调整前"
            onFileChange={(event) => handleComparisonFileChange("before", event)}
            onSampleChange={setBeforeSample}
            onSourceChange={setBeforeSource}
            sample={beforeSample}
            samples={samples}
            source={beforeSource}
          />

          <ComparisonInput
            file={afterFile}
            label="调整后"
            onFileChange={(event) => handleComparisonFileChange("after", event)}
            onSampleChange={setAfterSample}
            onSourceChange={setAfterSource}
            sample={afterSample}
            samples={samples}
            source={afterSource}
          />

          <button
            disabled={isLoading || isComparing || apiStatus !== "online"}
            onClick={analyzeComparison}
            type="button"
          >
            {isComparing ? "对比分析中..." : "生成前后对比"}
          </button>
        </section>

        <section className="control-panel">
          <div className="panel-heading">
            <h2>样例视频</h2>
            <p>推荐样例用于课堂演示和端到端验证。</p>
          </div>
          <select
            value={selectedSample}
            onChange={(event) => setSelectedSample(event.target.value)}
          >
            {samples.map((sample) => (
              <option key={sample.filename} value={sample.filename}>
                {sample.recommended ? "推荐 - " : ""}
                {sample.filename}
              </option>
            ))}
          </select>
          {selectedSampleMeta ? (
            <div className="sample-note">
              <strong>{selectedSampleMeta.label}</strong>
              <span>{selectedSampleMeta.size_mb} MB</span>
              <p>{selectedSampleMeta.notes}</p>
            </div>
          ) : null}
          <button disabled={isLoading || isComparing || !selectedSample} onClick={analyzeSelectedSample}>
            {isLoading ? "分析中..." : "分析样例"}
          </button>
        </section>

        <form className="control-panel" onSubmit={analyzeUploadedVideo}>
          <div className="panel-heading">
            <h2>上传视频</h2>
            <p>固定侧面、全身和整车入镜，结果会更稳定。</p>
          </div>
          <label className="file-box">
            <span>{file ? file.name : "选择本地视频"}</span>
            <input accept="video/*" type="file" onChange={handleFileChange} />
          </label>
          <button disabled={isLoading || isComparing} type="submit">
            {isLoading ? "分析中..." : "分析上传视频"}
          </button>
        </form>

        <form className="control-panel" onSubmit={analyzeUploadedImage}>
          <div className="panel-heading">
            <h2>上传图片</h2>
            <p>适合快速测试单帧姿态；正式评估仍建议优先使用侧面视频。</p>
          </div>
          <label className="file-box">
            <span>{imageFile ? imageFile.name : "选择本地图片"}</span>
            <input accept="image/*" type="file" onChange={handleImageFileChange} />
          </label>
          <button disabled={isLoading || isComparing} type="submit">
            {isLoading ? "分析中..." : "分析上传图片"}
          </button>
        </form>

        {error ? <p className="error">{error}</p> : null}
      </aside>

      <section className="workspace">
        <header className="workspace-topbar">
          <div>
            <p className="eyebrow">当前会话</p>
            <h2>{comparison ? "前后对比" : result ? "分析结果" : "等待分析"}</h2>
          </div>
          <div className="topbar-actions">
            <span>
              {hasComparison
                ? "已生成对比报告"
                : selectedSampleMeta?.recommended
                  ? "推荐样例已选"
                  : "可上传视频 / 图片"}
            </span>
            <strong>{serviceStatusLabel}</strong>
          </div>
        </header>
        {comparison ? (
          <ComparisonReport comparison={comparison} />
        ) : result ? (
          <AnalysisReport context={context} result={result} />
        ) : (
          <EmptyState />
        )}
      </section>
    </main>
  );
}

function WorkflowRail({
  apiStatus,
  hasResult,
  isLoading,
}: {
  apiStatus: "checking" | "online" | "offline";
  hasResult: boolean;
  isLoading: boolean;
}) {
  return (
    <nav className="workflow-rail" aria-label="分析流程">
      {WORKFLOW_STEPS.map((step, index) => {
        const state =
          index === 0
            ? apiStatus === "online"
              ? "done"
              : apiStatus === "offline"
                ? "blocked"
                : "active"
            : index === 1
              ? "done"
              : index === 2
                ? isLoading
                  ? "active"
                  : hasResult
                    ? "done"
                    : "idle"
                : hasResult
                  ? "active"
                  : "idle";
        return (
          <div className={`workflow-step ${state}`} key={step}>
            <span>{index + 1}</span>
            <strong>{step}</strong>
          </div>
        );
      })}
    </nav>
  );
}

function ComparisonInput({
  file,
  label,
  onFileChange,
  onSampleChange,
  onSourceChange,
  sample,
  samples,
  source,
}: {
  file: File | null;
  label: string;
  onFileChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onSampleChange: (value: string) => void;
  onSourceChange: (value: ComparisonSource) => void;
  sample: string;
  samples: SampleVideo[];
  source: ComparisonSource;
}) {
  return (
    <div className="comparison-input">
      <div className="comparison-input-top">
        <strong>{label}</strong>
        <div className="segmented-control" aria-label={`${label}来源`}>
          <button
            className={source === "sample" ? "active" : ""}
            onClick={() => onSourceChange("sample")}
            type="button"
          >
            样例
          </button>
          <button
            className={source === "upload" ? "active" : ""}
            onClick={() => onSourceChange("upload")}
            type="button"
          >
            上传
          </button>
        </div>
      </div>

      {source === "sample" ? (
        <select value={sample} onChange={(event) => onSampleChange(event.target.value)}>
          {samples.map((item) => (
            <option key={item.filename} value={item.filename}>
              {item.recommended ? "推荐 - " : ""}
              {item.filename}
            </option>
          ))}
        </select>
      ) : (
        <label className="file-box compact">
          <span>{file ? file.name : `选择${label}视频`}</span>
          <input accept="video/*" type="file" onChange={onFileChange} />
        </label>
      )}
    </div>
  );
}

function RiderQuestionnaire({
  context,
  onChange,
  onToggleDiscomfort,
}: {
  context: RiderContext;
  onChange: <K extends keyof RiderContext>(key: K, value: RiderContext[K]) => void;
  onToggleDiscomfort: (option: string) => void;
}) {
  return (
    <section className="control-panel questionnaire">
      <div className="panel-heading">
        <h2>骑行问卷</h2>
        <p>这些信息会进入 agent 上下文，用来解释同一组角度在不同目标下的含义。</p>
      </div>

      <label>
        <span>车型</span>
        <select value={context.bike_type} onChange={(event) => onChange("bike_type", event.target.value)}>
          <option>公路车</option>
          <option>山地车</option>
          <option>Gravel</option>
          <option>通勤车</option>
          <option>室内骑行台</option>
        </select>
      </label>

      <label>
        <span>骑行目标</span>
        <select value={context.goal} onChange={(event) => onChange("goal", event.target.value)}>
          <option>舒适和长距离</option>
          <option>竞速效率</option>
          <option>通勤实用</option>
          <option>恢复训练</option>
          <option>综合平衡</option>
        </select>
      </label>

      <label>
        <span>骑行频率</span>
        <input
          value={context.ride_frequency}
          onChange={(event) => onChange("ride_frequency", event.target.value)}
          placeholder="例如：每周 2-3 次，每次 1-2 小时"
        />
      </label>

      <div className="field-group">
        <span>不适位置</span>
        <div className="chip-grid">
          {DISCOMFORT_OPTIONS.map((option) => (
            <button
              className={context.discomfort.includes(option) ? "chip active" : "chip"}
              key={option}
              onClick={() => onToggleDiscomfort(option)}
              type="button"
            >
              {option}
            </button>
          ))}
        </div>
      </div>

      <label>
        <span>近期改动</span>
        <input
          value={context.recent_changes}
          onChange={(event) => onChange("recent_changes", event.target.value)}
          placeholder="例如：换过坐垫、把立、锁片"
        />
      </label>

      <label>
        <span>补充说明</span>
        <textarea
          value={context.notes}
          onChange={(event) => onChange("notes", event.target.value)}
          placeholder="描述你最想解决的问题"
          rows={3}
        />
      </label>
    </section>
  );
}

function EmptyState() {
  return (
    <div className="empty-state">
      <div>
        <p className="eyebrow">就绪</p>
        <h2>先运行一次样例分析</h2>
        <p>完成后会显示姿态关键帧、角度指标、车身标点工具、曲线和综合报告。</p>
      </div>
      <div className="empty-grid">
        <article>
          <span>01</span>
          <strong>MediaPipe 姿态识别</strong>
          <p>提取肩、髋、膝、踝等人体点，计算骑姿角度。</p>
        </article>
        <article>
          <span>02</span>
          <strong>半自动车身标点</strong>
          <p>人工确认五通、轮轴、坐垫和车把，减少公开模型缺口影响。</p>
        </article>
        <article>
          <span>03</span>
          <strong>综合报告草稿</strong>
          <p>把人体角度、车身估算和问卷上下文合并成建议。</p>
        </article>
      </div>
    </div>
  );
}

function AnalysisReport({ context, result }: { context: RiderContext; result: AnalysisResponse }) {
  const quality = getQualityDisplay(result);
  const validRatio = result.valid_frame_ratio === null ? "-" : `${Math.round(result.valid_frame_ratio * 100)}%`;

  return (
    <div className="report">
      <header className="report-header">
        <div>
          <p className="eyebrow">分析结果</p>
          <h2>{result.filename}</h2>
          <p>{result.summary}</p>
        </div>
        <div className="score-card">
          <span>RideFit Score</span>
          <strong>{result.score}</strong>
          <small>/ 100</small>
        </div>
      </header>

      <section className={`quality-banner ${quality.tone}`}>
        <div>
          <span>{quality.label}</span>
          <strong>{quality.title}</strong>
        </div>
        <p>{quality.description}</p>
      </section>

      <div className="quality-grid">
        <StatCard label="有效帧" value={String(result.frames_analyzed)} tone={quality.tone} />
        <StatCard label="有效占比" value={validRatio} tone={quality.tone} />
        <StatCard label="视频时长" value={`${result.duration_seconds ?? "-"}s`} />
        <StatCard label="采样帧" value={String(result.sampled_frames || result.angle_series.length)} />
      </div>

      {result.quality_warnings.length > 0 ? (
        <div className="quality-warnings">
          {result.quality_warnings.map((warning) => (
            <span key={warning}>{warning}</span>
          ))}
        </div>
      ) : null}

      <section className="context-card">
        <div className="panel-heading">
          <h2>问卷上下文</h2>
          <p>报告会按骑行目标和不适位置解释同一组姿态指标。</p>
        </div>
        <div className="context-list">
          {result.context_summary.map((item) => (
            <span key={item}>{item}</span>
          ))}
        </div>
      </section>

      {result.preview_image ? (
        <BikeGeometryMarker context={context} imageSrc={result.preview_image} result={result} />
      ) : null}

      <div className="metrics-grid">
        {result.metrics.map((metric) => (
          <article className={`metric-card ${metric.status}`} key={metric.name}>
            <span>{metric.name}</span>
            <strong>
              {metric.value.toFixed(1)}
              <small>{metric.unit}</small>
            </strong>
            <p>{metric.reference}</p>
          </article>
        ))}
      </div>

      {result.angle_series.length > 1 ? (
        <div className="chart-card">
          <div className="panel-heading">
            <h2>膝关节角度曲线</h2>
            <p>当前曲线使用通过质量过滤的有效姿态帧。</p>
          </div>
          <AngleChart series={result.angle_series} />
        </div>
      ) : null}

      <div className="recommendations">
        <div className="panel-heading">
          <h2>调整建议</h2>
          <p>建议先小幅调整，每次只改一个变量，再用同一机位对比。</p>
        </div>
        {result.recommendations.map((item) => (
          <article className={`recommendation ${item.severity}`} key={item.title}>
            <h3>{item.title}</h3>
            <p>{item.detail}</p>
          </article>
        ))}
      </div>
    </div>
  );
}

function ComparisonReport({ comparison }: { comparison: ComparisonResult }) {
  const beforeQuality = getQualityDisplay(comparison.before);
  const afterQuality = getQualityDisplay(comparison.after);
  const scoreDelta = comparison.after.score - comparison.before.score;
  const scoreTone = scoreDelta > 2 ? "good" : scoreDelta < -2 ? "bad" : "warn";
  const rows = buildComparisonRows(comparison.before, comparison.after);
  const afterWatchItems = comparison.after.metrics.filter((metric) => metric.status !== "normal");

  return (
    <div className="comparison-report">
      <header className="comparison-hero">
        <div>
          <p className="eyebrow">前后对比</p>
          <h2>调整效果对比报告</h2>
          <p>{comparisonSummary(comparison.before, comparison.after)}</p>
        </div>
        <div className={`comparison-score ${scoreTone}`}>
          <span>分数变化</span>
          <strong>{formatSigned(scoreDelta)}</strong>
          <small>{comparison.before.score} → {comparison.after.score}</small>
        </div>
      </header>

      <div className="comparison-pair">
        <ComparisonSnapshot label="调整前" qualityTone={beforeQuality.tone} result={comparison.before} />
        <ComparisonSnapshot label="调整后" qualityTone={afterQuality.tone} result={comparison.after} />
      </div>

      <section className="comparison-table-card">
        <div className="panel-heading">
          <h2>核心指标变化</h2>
          <p>正值表示调整后数值增加，负值表示调整后数值降低；是否更好需要结合参考区间和质量等级判断。</p>
        </div>
        <div className="comparison-table">
          <div className="comparison-table-head">
            <span>指标</span>
            <span>调整前</span>
            <span>调整后</span>
            <span>变化</span>
          </div>
          {rows.map((row) => (
            <div className="comparison-table-row" key={row.label}>
              <strong>{row.label}</strong>
              <span>{row.before}</span>
              <span>{row.after}</span>
              <span className={row.deltaClass}>{row.delta}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="comparison-insights">
        <div className="panel-heading">
          <h2>对比结论</h2>
          <p>系统只根据两次结构化分析结果做趋势判断，不替代专业 bike fitting。</p>
        </div>
        <article className={`recommendation ${scoreTone === "bad" ? "warning" : "info"}`}>
          <h3>{scoreDelta > 2 ? "调整后整体趋势更好" : scoreDelta < -2 ? "调整后结果需要复核" : "调整前后差异不大"}</h3>
          <p>{scoreDeltaDescription(scoreDelta)}</p>
        </article>
        {afterWatchItems.length > 0 ? (
          <article className="recommendation warning">
            <h3>调整后仍需关注</h3>
            <p>
              {afterWatchItems.map((metric) => `${metric.name} ${metric.value.toFixed(1)}${metric.unit}`).join("；")}
            </p>
          </article>
        ) : (
          <article className="recommendation info">
            <h3>调整后核心角度未触发明显警戒</h3>
            <p>继续用同一机位复拍，并观察不适位置是否同步改善。</p>
          </article>
        )}
        {comparison.after.quality_warnings.length > 0 ? (
          <article className="recommendation warning">
            <h3>调整后视频质量提示</h3>
            <p>{comparison.after.quality_warnings.join("；")}</p>
          </article>
        ) : null}
      </section>
    </div>
  );
}

function ComparisonSnapshot({
  label,
  qualityTone,
  result,
}: {
  label: string;
  qualityTone: "good" | "warn" | "bad";
  result: AnalysisResponse;
}) {
  const validRatio = result.valid_frame_ratio === null ? "-" : `${Math.round(result.valid_frame_ratio * 100)}%`;

  return (
    <article className={`comparison-snapshot ${qualityTone}`}>
      <div>
        <span>{label}</span>
        <strong>{result.filename}</strong>
      </div>
      <div className="snapshot-stats">
        <StatCard label="分数" value={String(result.score)} tone={qualityTone} />
        <StatCard label="可信度" value={result.quality_label} tone={qualityTone} />
        <StatCard label="有效帧" value={String(result.frames_analyzed)} />
        <StatCard label="有效占比" value={validRatio} />
      </div>
    </article>
  );
}

function BikeGeometryMarker({
  context,
  imageSrc,
  result,
}: {
  context: RiderContext;
  imageSrc: string;
  result: AnalysisResponse;
}) {
  const markerImageRef = useRef<HTMLDivElement | null>(null);
  const autoPrefillKeyRef = useRef("");
  const [activeKey, setActiveKey] = useState<BikeLandmarkKey>("bottom_bracket");
  const [landmarks, setLandmarks] = useState<LandmarkMap>({});
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 });
  const [referenceCm, setReferenceCm] = useState(getWheelbasePresetCm(context.bike_type));
  const [report, setReport] = useState<FittingReportResponse | null>(null);
  const [reportError, setReportError] = useState("");
  const [isReportLoading, setIsReportLoading] = useState(false);
  const [prefillWarnings, setPrefillWarnings] = useState<string[]>([]);
  const [isPrefillLoading, setIsPrefillLoading] = useState(false);
  const [draggingKey, setDraggingKey] = useState<BikeLandmarkKey | null>(null);
  const [prediction, setPrediction] = useState<BikeStructurePredictionResponse | null>(null);
  const [isFeedbackSaving, setIsFeedbackSaving] = useState(false);
  const [feedbackMessage, setFeedbackMessage] = useState("");
  const [feedbackError, setFeedbackError] = useState("");

  const geometry = useMemo(
    () => computeBikeGeometry(landmarks, imageSize, referenceCm),
    [landmarks, imageSize, referenceCm],
  );

  const readyForReport = Boolean(geometry.estimate.wheelbase_cm);

  useEffect(() => {
    setReferenceCm(getWheelbasePresetCm(context.bike_type));
    setReport(null);
    setReportError("");
  }, [context.bike_type]);

  useEffect(() => {
    const prefillKey = `${result.filename}|${imageSrc}`;
    if (!imageSrc || autoPrefillKeyRef.current === prefillKey) {
      return;
    }
    autoPrefillKeyRef.current = prefillKey;
    setLandmarks({});
    setActiveKey("bottom_bracket");
    void prefillLandmarks();
  }, [imageSrc, result.filename]);

  function commitLandmarkFromClient(clientX: number, clientY: number, key: BikeLandmarkKey) {
    const rect = markerImageRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0 || rect.height <= 0) {
      return;
    }
    const x = clamp01((clientX - rect.left) / rect.width);
    const y = clamp01((clientY - rect.top) / rect.height);
    setLandmarks((current) => ({
      ...current,
      [key]: {
        x,
        y,
        confidence: current[key]?.confidence ?? 1,
      },
    }));
    setReport(null);
    setReportError("");
    setPrefillWarnings([]);
    setFeedbackMessage("");
    setFeedbackError("");
  }

  function handleImageClick(event: MouseEvent<HTMLDivElement>) {
    commitLandmarkFromClient(event.clientX, event.clientY, activeKey);
  }

  function handleLandmarkPointerDown(event: PointerEvent<HTMLSpanElement>, key: BikeLandmarkKey) {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    setActiveKey(key);
    setDraggingKey(key);
    commitLandmarkFromClient(event.clientX, event.clientY, key);
  }

  function handleMarkerPointerMove(event: PointerEvent<HTMLDivElement>) {
    if (!draggingKey) {
      return;
    }
    event.preventDefault();
    commitLandmarkFromClient(event.clientX, event.clientY, draggingKey);
  }

  function stopDragging() {
    setDraggingKey(null);
  }

  function resetLandmarks() {
    setLandmarks({});
    setActiveKey("bottom_bracket");
    setReport(null);
    setReportError("");
    setPrefillWarnings([]);
    setPrediction(null);
    setFeedbackMessage("");
    setFeedbackError("");
  }

  async function prefillLandmarks() {
    setIsPrefillLoading(true);
    setReport(null);
    setReportError("");
    setPrefillWarnings([]);

    try {
      const imageResponse = await fetch(imageSrc);
      if (!imageResponse.ok) {
        throw new Error("无法读取当前关键帧图片。");
      }
      const imageBlob = await imageResponse.blob();
      const formData = new FormData();
      formData.append("file", imageBlob, "ridefit-preview.jpg");

      const response = await fetch(`${API_BASE}/api/bike-structure/predict`, {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`自动预填失败：${response.status} ${detail}`);
      }

      const nextPrediction = (await response.json()) as BikeStructurePredictionResponse;
      setPrediction(nextPrediction);
      if (!nextPrediction.selected) {
        setPrefillWarnings(
          nextPrediction.warnings.length ? nextPrediction.warnings : ["未识别到完整自行车结构，请继续手动标点。"],
        );
        return;
      }

      const nextLandmarks: LandmarkMap = {};
      const skippedLandmarks: string[] = [];
      for (const item of BIKE_LANDMARKS) {
        const predicted = nextPrediction.selected.landmarks[item.key];
        if (predicted) {
          if (predicted.confidence < BIKE_STRUCTURE_PREFILL_MIN_CONFIDENCE) {
            skippedLandmarks.push(`${item.label} ${predicted.confidence.toFixed(2)}`);
          }
          nextLandmarks[item.key] = {
            x: clamp01(predicted.x),
            y: clamp01(predicted.y),
            confidence: predicted.confidence,
          };
        }
      }
      setLandmarks(nextLandmarks);
      const nextWarnings = [...nextPrediction.warnings];
      if (skippedLandmarks.length > 0) {
        nextWarnings.push(`低置信度点位已自动放置，请重点拖拽复核：${skippedLandmarks.join("、")}`);
      }
      if (Object.keys(nextLandmarks).length === 0) {
        nextWarnings.push("未找到置信度足够的车身点，请继续手动标点。");
      }
      setPrefillWarnings(
        nextWarnings.length ? nextWarnings : ["已自动预填高置信度点位，请逐点检查后再生成综合报告。"],
      );
    } catch (caught) {
      setPrediction(null);
      setPrefillWarnings([
        caught instanceof Error ? caught.message : "自动预填失败，请继续手动标点。",
      ]);
    } finally {
      setIsPrefillLoading(false);
    }
  }

  async function generateFittingReport() {
    setIsReportLoading(true);
    setReportError("");

    try {
      const response = await fetch(`${API_BASE}/api/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          analysis: {
            filename: result.filename,
            score: result.score,
            summary: result.summary,
            context_summary: result.context_summary,
            metrics: result.metrics,
            recommendations: result.recommendations,
            capture_type: result.capture_type,
            quality_level: result.quality_level,
            quality_label: result.quality_label,
            quality_warnings: result.quality_warnings,
            sampled_frames: result.sampled_frames,
            frames_analyzed: result.frames_analyzed,
            valid_frame_ratio: result.valid_frame_ratio,
            duration_seconds: result.duration_seconds,
          },
          context,
          geometry: {
            ...geometry.estimate,
            landmarks: toReportLandmarks(landmarks),
          },
        }),
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`报告生成失败：${response.status} ${detail}`);
      }
      setReport((await response.json()) as FittingReportResponse);
    } catch (caught) {
      setReportError(caught instanceof Error ? caught.message : "报告生成失败，请稍后重试。");
    } finally {
      setIsReportLoading(false);
    }
  }

  async function saveFeedbackSample() {
    setIsFeedbackSaving(true);
    setFeedbackMessage("");
    setFeedbackError("");

    try {
      const response = await fetch(`${API_BASE}/api/bike-structure/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: result.filename,
          image_data_url: imageSrc,
          context,
          geometry: {
            ...geometry.estimate,
            landmarks: toReportLandmarks(landmarks),
          },
          prediction,
          note: "Saved from RideFit marker UI after manual landmark review.",
        }),
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(`保存训练样本失败：${response.status} ${detail}`);
      }
      const saved = (await response.json()) as BikeStructureFeedbackResponse;
      setFeedbackMessage(`已保存训练样本：${saved.sample_id}`);
    } catch (caught) {
      setFeedbackError(caught instanceof Error ? caught.message : "保存训练样本失败，请稍后重试。");
    } finally {
      setIsFeedbackSaving(false);
    }
  }

  return (
    <section className="bike-marker-card">
      <div className="panel-heading">
        <h2>半自动车身标点</h2>
        <p>依次点击关键帧上的五通、坐垫、车把和轮轴，系统按轮轴距离估算车身参数。</p>
      </div>

      <div className="marker-tools">
        <div className="landmark-buttons">
          {BIKE_LANDMARKS.map((item) => (
            <button
              className={activeKey === item.key ? "landmark-button active" : "landmark-button"}
              key={item.key}
              onClick={() => setActiveKey(item.key)}
              style={{ "--landmark-color": item.color } as LandmarkStyle}
              type="button"
            >
              {landmarks[item.key] ? "✓ " : ""}
              {item.label}
            </button>
          ))}
        </div>
        <label className="scale-input">
          <span>前后轮轴实际距离 cm（{context.bike_type} 默认 {getWheelbasePresetCm(context.bike_type)}）</span>
          <input
            min="40"
            onChange={(event) => setReferenceCm(Number(event.target.value) || 0)}
            type="number"
            value={referenceCm}
          />
        </label>
        <button className="secondary-button" onClick={resetLandmarks} type="button">
          重置标点
        </button>
        <button className="secondary-button" disabled={isPrefillLoading} onClick={prefillLandmarks} type="button">
          {isPrefillLoading ? "自动预填中..." : "自动预填标点"}
        </button>
      </div>
      {prefillWarnings.length > 0 ? (
        <div className="quality-warnings">
          {prefillWarnings.map((warning) => (
            <span key={warning}>{warning}</span>
          ))}
        </div>
      ) : null}

      <div className="marker-layout">
        <div
          className="marker-image"
          onClick={handleImageClick}
          onPointerCancel={stopDragging}
          onPointerLeave={stopDragging}
          onPointerMove={handleMarkerPointerMove}
          onPointerUp={stopDragging}
          ref={markerImageRef}
        >
          <img
            alt="用于车身标点的关键帧"
            onLoad={(event) =>
              setImageSize({
                width: event.currentTarget.naturalWidth,
                height: event.currentTarget.naturalHeight,
              })
            }
            src={imageSrc}
          />
          <svg className="marker-overlay" viewBox="0 0 100 100" preserveAspectRatio="none">
            {lineBetween(landmarks.rear_axle, landmarks.front_axle)}
            {lineBetween(landmarks.bottom_bracket, landmarks.saddle_top)}
            {lineBetween(landmarks.bottom_bracket, landmarks.handlebar_contact)}
          </svg>
          {BIKE_LANDMARKS.map((item) => {
            const point = landmarks[item.key];
            if (!point) {
              return null;
            }
            return (
              <span
                className={draggingKey === item.key ? "landmark-dot dragging" : "landmark-dot"}
                key={item.key}
                onClick={(event) => event.stopPropagation()}
                onPointerDown={(event) => handleLandmarkPointerDown(event, item.key)}
                style={{
                  "--landmark-color": item.color,
                  left: `${point.x * 100}%`,
                  top: `${point.y * 100}%`,
                } as LandmarkStyle}
                title={`${item.label}${point.confidence === undefined ? "" : ` confidence ${point.confidence.toFixed(2)}`}`}
              >
                {item.shortLabel}
              </span>
            );
          })}
        </div>

        <div className="geometry-panel">
          <h3>车身参数估算</h3>
          <p>当前先用前后轮轴距离作为比例尺。数值只适合侧面固定机位下的粗略估算。</p>
          <GeometryRow label="轴距" value={formatGeometryValue(geometry.display.wheelbase)} />
          <GeometryRow label="坐垫高度" value={formatGeometryValue(geometry.display.saddleHeight)} />
          <GeometryRow label="坐垫后移" value={formatGeometryValue(geometry.display.saddleSetback)} />
          <GeometryRow label="把位 reach" value={formatGeometryValue(geometry.display.handlebarReach)} />
          <GeometryRow label="把位 drop" value={formatGeometryValue(geometry.display.handlebarDrop)} />
          <div className="geometry-note">
            缺少点位时会显示 “-”。最终建议要结合人体角度、问卷和前后对比，不只看车身参数。
          </div>
          <button disabled={isReportLoading || !readyForReport} onClick={generateFittingReport} type="button">
            {isReportLoading ? "生成中..." : "生成综合报告"}
          </button>
          <button
            className="secondary-button"
            disabled={isFeedbackSaving || geometry.estimate.completed_points.length === 0}
            onClick={saveFeedbackSample}
            type="button"
          >
            {isFeedbackSaving ? "保存中..." : "保存为训练样本"}
          </button>
          {reportError ? <p className="error">{reportError}</p> : null}
          {feedbackMessage ? <p className="success-message">{feedbackMessage}</p> : null}
          {feedbackError ? <p className="error">{feedbackError}</p> : null}
        </div>
      </div>

      {report ? <GeneratedFittingReport report={report} /> : null}
    </section>
  );
}

function GeneratedFittingReport({ report }: { report: FittingReportResponse }) {
  return (
    <section className="generated-report">
      <div className="panel-heading">
        <h2>{report.title}</h2>
        <p>{report.executive_summary}</p>
      </div>

      <div className="report-section-grid">
        {report.sections.map((section) => (
          <article className="report-section" key={section.title}>
            <h3>{section.title}</h3>
            <p>{section.body}</p>
          </article>
        ))}
      </div>

      <div className="panel-heading">
        <h3>综合建议</h3>
      </div>
      <div className="recommendations compact">
        {report.recommendations.map((item) => (
          <article className={`recommendation ${item.severity}`} key={item.title}>
            <h3>{item.title}</h3>
            <p>{item.detail}</p>
          </article>
        ))}
      </div>

      <details className="agent-context">
        <summary>Agent 上下文</summary>
        <ul>
          {report.agent_context.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </details>

      <details className="agent-context">
        <summary>限制说明</summary>
        <ul>
          {report.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}

function lineBetween(a?: Point, b?: Point) {
  if (!a || !b) {
    return null;
  }
  return (
    <line
      className="marker-line"
      x1={a.x * 100}
      x2={b.x * 100}
      y1={a.y * 100}
      y2={b.y * 100}
    />
  );
}

function toReportLandmarks(landmarks: LandmarkMap): Partial<Record<BikeLandmarkKey, BikeStructureKeypoint>> {
  return Object.fromEntries(
    BIKE_LANDMARKS.flatMap((item) => {
      const point = landmarks[item.key];
      if (!point) {
        return [];
      }
      return [
        [
          item.key,
          {
            x: point.x,
            y: point.y,
            confidence: point.confidence ?? 1,
          },
        ],
      ];
    }),
  ) as Partial<Record<BikeLandmarkKey, BikeStructureKeypoint>>;
}

function GeometryRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="geometry-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function computeBikeGeometry(
  landmarks: LandmarkMap,
  imageSize: { width: number; height: number },
  referenceCm: number,
): BikeGeometryResult {
  const px = (point?: Point) =>
    point && imageSize.width > 0 && imageSize.height > 0
      ? { x: point.x * imageSize.width, y: point.y * imageSize.height }
      : undefined;

  const bottomBracket = px(landmarks.bottom_bracket);
  const saddleTop = px(landmarks.saddle_top);
  const saddleNose = px(landmarks.saddle_nose);
  const handlebar = px(landmarks.handlebar_contact);
  const frontAxle = px(landmarks.front_axle);
  const rearAxle = px(landmarks.rear_axle);
  const wheelbasePx = distance(frontAxle, rearAxle);
  const scale = wheelbasePx && referenceCm > 0 ? referenceCm / wheelbasePx : null;
  const forwardSign = frontAxle && rearAxle ? Math.sign(frontAxle.x - rearAxle.x) || 1 : 1;
  const scaled = (value?: number | null) =>
    value === undefined || value === null || Number.isNaN(value)
      ? null
      : scale
        ? value * scale
        : value;
  const unit = scale ? "cm" : "px";
  const horizontal = (point?: Point, origin?: Point) =>
    point && origin ? (point.x - origin.x) * forwardSign : undefined;
  const saddleHeight = scaled(distance(bottomBracket, saddleTop));
  const saddleSetback = scaled(negate(horizontal(saddleNose, bottomBracket)));
  const handlebarReach = scaled(horizontal(handlebar, bottomBracket));
  const handlebarDrop = scaled(handlebar && saddleTop ? handlebar.y - saddleTop.y : undefined);
  const wheelbase = scaled(wheelbasePx);

  return {
    estimate: {
      wheelbase_cm: scale ? wheelbase : null,
      saddle_height_cm: scale ? saddleHeight : null,
      saddle_setback_cm: scale ? saddleSetback : null,
      handlebar_reach_cm: scale ? handlebarReach : null,
      handlebar_drop_cm: scale ? handlebarDrop : null,
      scale_reference_cm: referenceCm > 0 ? referenceCm : null,
      completed_points: BIKE_LANDMARKS.filter((item) => landmarks[item.key]).map((item) => item.label),
      landmarks: toReportLandmarks(landmarks),
    },
    display: {
      wheelbase: { label: unit, value: wheelbase },
      saddleHeight: { label: unit, value: saddleHeight },
      saddleSetback: { label: unit, value: saddleSetback },
      handlebarReach: { label: unit, value: handlebarReach },
      handlebarDrop: { label: unit, value: handlebarDrop },
    },
  };
}

function formatGeometryValue(value: GeometryValue) {
  if (value.value === null) {
    return "-";
  }
  if (value.label === "cm") {
    return `${value.value.toFixed(1)} cm`;
  }
  return `${value.value.toFixed(0)} px`;
}

function distance(a?: Point, b?: Point) {
  if (!a || !b) {
    return undefined;
  }
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function negate(value?: number) {
  return value === undefined ? undefined : -value;
}

function clamp01(value: number) {
  return Math.max(0, Math.min(1, value));
}

function getWheelbasePresetCm(bikeType: string) {
  return BIKE_WHEELBASE_PRESETS_CM[bikeType] ?? 100;
}

function StatCard({
  label,
  value,
  tone = "neutral",
}: {
  label: string;
  value: string;
  tone?: "neutral" | "good" | "warn" | "bad";
}) {
  return (
    <article className={`stat-card ${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  );
}

function getQualityDisplay(result: AnalysisResponse): {
  label: string;
  title: string;
  description: string;
  tone: "good" | "warn" | "bad";
} {
  if (result.quality_level === "excellent") {
    return {
      label: result.quality_label,
      title: "有效帧充足，可以作为本次正式分析依据。",
      description: "仍建议每次只调整一个变量，并用同一机位复拍验证。",
      tone: "good",
    };
  }
  if (result.quality_level === "usable") {
    return {
      label: result.quality_label,
      title: "结果适合初筛和方向性判断。",
      description: "有效帧未达到正式建议标准，关键调整前建议补拍更稳定的视频。",
      tone: "warn",
    };
  }
  if (result.quality_level === "single_image") {
    return {
      label: result.quality_label,
      title: "单张图片只适合快速初筛。",
      description: "图片只有一个姿态帧，可继续做车身标点，但正式报告优先使用 10-20 秒侧面视频。",
      tone: "warn",
    };
  }
  if (result.quality_level === "weak") {
    return {
      label: result.quality_label,
      title: "有效姿态帧偏少，建议谨慎解读。",
      description: "当前结果可以帮助发现明显问题，但不适合直接定案。",
      tone: "warn",
    };
  }
  return {
    label: result.quality_label,
    title: "未达到分析质量要求。",
    description: "请重新拍摄侧面影像，确保全身、整车、肩髋膝踝和手臂都清楚可见。",
    tone: "bad",
  };
}

function buildComparisonRows(before: AnalysisResponse, after: AnalysisResponse) {
  const baseRows = [
    {
      label: "RideFit Score",
      beforeValue: before.score,
      afterValue: after.score,
      unit: "",
      decimals: 0,
    },
    {
      label: "有效帧",
      beforeValue: before.frames_analyzed,
      afterValue: after.frames_analyzed,
      unit: "",
      decimals: 0,
    },
  ];
  const metricRows = after.metrics
    .map((afterMetric) => {
      const beforeMetric = before.metrics.find((metric) => metric.name === afterMetric.name);
      if (!beforeMetric) {
        return null;
      }
      return {
        label: afterMetric.name,
        beforeValue: beforeMetric.value,
        afterValue: afterMetric.value,
        unit: afterMetric.unit,
        decimals: 1,
      };
    })
    .filter((row): row is NonNullable<typeof row> => row !== null);

  return [...baseRows, ...metricRows].map((row) => {
    const delta = row.afterValue - row.beforeValue;
    return {
      label: row.label,
      before: formatMetricValue(row.beforeValue, row.unit, row.decimals),
      after: formatMetricValue(row.afterValue, row.unit, row.decimals),
      delta: `${formatSigned(delta, row.decimals)}${row.unit ? ` ${row.unit}` : ""}`,
      deltaClass: delta > 0 ? "positive" : delta < 0 ? "negative" : "neutral",
    };
  });
}

function formatMetricValue(value: number, unit: string, decimals: number) {
  const formatted = decimals === 0 ? value.toFixed(0) : value.toFixed(decimals);
  return unit ? `${formatted} ${unit}` : formatted;
}

function formatSigned(value: number, decimals = 0) {
  const rounded = decimals === 0 ? value.toFixed(0) : value.toFixed(decimals);
  if (value > 0) {
    return `+${rounded}`;
  }
  return rounded;
}

function comparisonSummary(before: AnalysisResponse, after: AnalysisResponse) {
  const scoreDelta = after.score - before.score;
  const beforeQuality = before.quality_label;
  const afterQuality = after.quality_label;
  if (scoreDelta > 2) {
    return `调整后分数提高 ${scoreDelta} 分，可信度从“${beforeQuality}”变为“${afterQuality}”。`;
  }
  if (scoreDelta < -2) {
    return `调整后分数下降 ${Math.abs(scoreDelta)} 分，建议检查拍摄质量和调整变量。`;
  }
  return `两次分析分数接近，重点查看单项角度和不适反馈是否发生变化。`;
}

function scoreDeltaDescription(delta: number) {
  if (delta > 2) {
    return "可以把本次调整作为较优方向，但仍建议保持同一机位复拍，并只继续微调一个变量。";
  }
  if (delta < -2) {
    return "这不一定代表调整失败，也可能来自拍摄角度、遮挡或踏频差异；建议先复拍确认，再决定是否回退。";
  }
  return "当前变化幅度较小，更适合结合身体不适反馈和车身标点结果继续判断。";
}

function AngleChart({ series }: { series: AngleSample[] }) {
  const width = 720;
  const height = 220;
  const padding = 28;
  const values = series.map((item) => item.knee);
  const min = Math.min(...values) - 4;
  const max = Math.max(...values) + 4;
  const span = Math.max(1, max - min);

  const points = series
    .map((item, index) => {
      const x = padding + (index / Math.max(1, series.length - 1)) * (width - padding * 2);
      const y = height - padding - ((item.knee - min) / span) * (height - padding * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <svg aria-label="膝关节角度变化曲线" viewBox={`0 0 ${width} ${height}`} role="img">
      <line className="reference-line" x1={padding} x2={width - padding} y1="78" y2="78" />
      <line className="reference-line" x1={padding} x2={width - padding} y1="116" y2="116" />
      <polyline className="angle-line" points={points} />
      <text x={padding} y="24">
        max {Math.max(...values).toFixed(1)} deg
      </text>
      <text x={padding} y={height - 8}>
        min {Math.min(...values).toFixed(1)} deg
      </text>
    </svg>
  );
}
