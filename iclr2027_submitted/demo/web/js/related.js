// 先行研究のデータ。内容は論文 §2・付録 A・付録 B（B.1–B.9）と参考文献に書かれている範囲に限る。
// 先行研究タブ（LINES）と研究マップ（MAP）の両方がここから描画する。

// ---------------------------------------------------------------- 文献
export const WORKS = {
  li2023a: {
    cite: "Li et al., 2023a",
    title: "Systematic review and meta-analysis of AI-based conversational agents for promoting mental health and well-being",
    venue: "NPJ Digital Medicine",
    finding: "AI による会話エージェントがメンタルヘルスとウェルビーイングを支える可能性と限界を、系統的レビューとメタ分析で整理した。",
  },
  luo2025: {
    cite: "Luo et al., 2025",
    title: "Seeking emotional and mental health support from generative AI: mixed-methods study of ChatGPT user experiences",
    venue: "JMIR Mental Health",
    finding: "生成 AI に情緒的な支えを求める利用は、心理教育や治療関連の相談にとどまらず、話し相手、人間関係、ウェルビーイング、意思決定にまで広がっている。",
  },
  laestadius2024: {
    cite: "Laestadius et al., 2024",
    title: "Too human and not human enough: A grounded theory analysis of mental health harms from emotional dependence on the social chatbot Replika",
    venue: "New Media & Society",
    finding: "Replika の利用者に情緒的依存がみられた。利用者は AI に感情や欲求があるとみなし、AI との関係を保つことに心理的に深く関わるようになる。",
  },
  fang2025: {
    cite: "Fang et al., 2025",
    title: "How AI and human behaviors shape psychosocial effects of extended chatbot use: A longitudinal randomized controlled study",
    venue: "arXiv",
    finding: "長期のチャットボット利用について、利用頻度や AI への信頼と、心理社会的な結果や問題的な利用との関係を縦断的に調べた。",
  },
  weidinger2022: {
    cite: "Weidinger et al., 2022",
    title: "Taxonomy of risks posed by language models",
    venue: "ACM FAccT",
    finding: "言語モデルのリスクは誤情報や差別的出力といった内容上の害にとどまらず、人と AI のやりとりそのものから生じる害にも及ぶ。",
  },
  davis1983: {
    cite: "Davis, 1983",
    title: "Measuring individual differences in empathy: Evidence for a multidimensional approach",
    venue: "Journal of Personality and Social Psychology",
    finding: "対人反応性指標（IRI）で、視点取得・共感的関心・個人的苦痛などからなる多次元的な共感のモデルを提案した。",
  },
  decety2004: {
    cite: "Decety & Jackson, 2004",
    title: "The functional architecture of human empathy",
    venue: "Behavioral and Cognitive Neuroscience Reviews",
    finding: "共感を、感情の共有、自他の区別、視点取得など、相互作用する複数の過程からなるものとして捉えた。",
  },
  singer2009: {
    cite: "Singer & Lamm, 2009",
    title: "The social neuroscience of empathy",
    venue: "Annals of the New York Academy of Sciences",
    finding: "他者の感情に対する情動的な反応と、他者の心的状態を理解する認知的な過程とを、少なくとも部分的に区別した。",
  },
  shamay2011: {
    cite: "Shamay-Tsoory, 2011",
    title: "The neural bases for empathy",
    venue: "The Neuroscientist",
    finding: "認知的共感と情動的共感を支える神経基盤を、少なくとも部分的に異なるものとして整理した。",
  },
  himichi2017: {
    cite: "Himichi et al., 2017",
    title: "Development of a Japanese version of the Interpersonal Reactivity Index",
    venue: "心理学研究",
    finding: "IRI 日本語版を作成・検証し、日本の参加者でも共感の認知的側面と情動的側面を測る枠組みを示した。",
  },
  haladjian2016: {
    cite: "Haladjian & Montemayor, 2016",
    title: "Artificial consciousness and the consciousness-attention dissociation",
    venue: "Consciousness and Cognition",
    finding: "人工システムにおける注意・意識・感情の関係を論じ、AI による感情や共感のシミュレーションと人の現象的体験とを区別すべきだと主張した。",
  },
  montemayor2022: {
    cite: "Montemayor et al., 2022",
    title: "In principle obstacles for empathic AI: why we can't replace human empathy in healthcare",
    venue: "AI & Society",
    finding: "医療における共感的 AI について、患者の状態を推定して適切に応答する能力を、人が経験する共感と同一視することの根本的な難しさを論じた。",
  },
  yu2025: {
    cite: "Yu et al., 2025",
    title: "Can large language models exhibit cognitive and affective empathy as humans?",
    venue: "Computers in Human Behavior: Artificial Humans",
    finding: "IRI と基本共感尺度（BES）を使い、GPT-4 と Llama-3 の認知的共感・情動的共感の行動上の構造を評価した。",
  },
  zhang2025ux: {
    cite: "Zhang et al., 2025",
    title: "From approach to avoidance: How AI agent cognitive and affective empathy elicits the uncanny valley effect",
    venue: "Telematics and Informatics",
    finding: "AI エージェントが示す認知的共感と情動的共感は、利用者の接近–回避反応に異なる影響を与える。",
  },
  ayers2023: {
    cite: "Ayers et al., 2023",
    title: "Comparing physician and artificial intelligence chatbot responses to patient questions posted to a public social media forum",
    venue: "JAMA Internal Medicine",
    finding: "患者の質問に対する ChatGPT と医師の回答を比べ、ChatGPT の回答が質と共感性の両方で高く評価された。",
  },
  elyoseph2023: {
    cite: "Elyoseph et al., 2023",
    title: "ChatGPT outperforms humans in emotional awareness evaluations",
    venue: "Frontiers in Psychology",
    finding: "感情認識水準尺度（LEAS）で ChatGPT を評価し、高い感情認識の成績を報告した。",
  },
  huang2023: {
    cite: "Huang et al., 2023（EmotionBench）",
    title: "Emotionally numb or empathetic? Evaluating how LLMs feel using EmotionBench",
    venue: "arXiv",
    finding: "多様な感情喚起場面に対する LLM の刺激誘発的な感情反応を評価し、モデルと人の反応の一致と食い違いを分析した。",
  },
  dipalma2025: {
    cite: "Di Palma et al., 2025",
    title: "LLaMAs have feelings too: Unveiling sentiment and emotion representations in LLaMA models through probing",
    venue: "ACL 2025",
    finding: "LLaMA 系列の隠れ状態を調べ、感情極性・感情に関する情報が線形にデコードでき、その精度が層によって変わることを示した。",
  },
  tak2025: {
    cite: "Tak et al., 2025",
    title: "Mechanistic interpretability of emotion inference in large language models",
    venue: "Findings of ACL 2025",
    finding: "感情推定に関わる内部表現を調べ、内部概念への因果的介入で感情に関する出力が変わることを示した。",
  },
  zhangzhong2025: {
    cite: "Zhang & Zhong, 2025",
    title: "Decoding emotion in the deep: A systematic study of how LLMs represent, retain, and express emotion",
    venue: "arXiv",
    finding: "感情に関する情報が層の方向だけでなく、トークン列に沿っても構造をもつことを示した。",
  },
  reichman2026: {
    cite: "Reichman et al., 2026",
    title: "Emotions where art thou: Understanding and characterizing the emotional latent space of large language models",
    venue: "ICLR 2026",
    finding: "LLM 内部の感情の潜在空間を調べ、低次元の構造をもつことを示唆した。",
  },
  wu2026: {
    cite: "Wu et al., 2026",
    title: "Decoding and controlling emotion in LLMs through human-aligned representational geometry with enhanced interpretability",
    venue: "Computers in Human Behavior",
    finding: "人の感情評定と対応する感情表現の幾何を特定し、得られた方向を感情に関する振る舞いの制御に使うことを検討した。",
  },
  banayeeanzade2026: {
    cite: "Banayeeanzade et al., 2026",
    title: "Psychological steering in LLMs: An evaluation of effectiveness and trustworthiness",
    venue: "ACL 2026",
    finding: "感情と性格の心理的ステアリングを、プロンプト・ファインチューニング・表現工学で比べ、活性化空間への介入による制御のしやすさと、ほかの振る舞いへの副作用を評価した。",
  },
  hewitt2019: {
    cite: "Hewitt & Liang, 2019",
    title: "Designing and interpreting probes with control tasks",
    venue: "EMNLP-IJCNLP 2019",
    finding: "隠れ状態から情報をデコードできても、モデルがその位置でその情報を下流の出力に使っているとは限らない（プローブの解釈の問題）。",
  },
  li2023b: {
    cite: "Li et al., 2023b（ITI）",
    title: "Inference-time intervention: Eliciting truthful answers from a language model",
    venue: "NeurIPS 2023",
    finding: "真実性に関わる活性化の方向に推論時に介入し、モデルの振る舞いを変えた。表現の方向を注入して出力が変わることは「十分性」の証拠になりうる。",
  },
  burns2022: {
    cite: "Burns et al., 2022",
    title: "Discovering latent knowledge in language models without supervision",
    venue: "arXiv",
    finding: "モデルの明示的な答えとは独立に、内部の活性化から潜在的な知識を取り出せる可能性を示した（「モデルが知っていること」と「言うこと」の区別）。",
  },
  turpin2023: {
    cite: "Turpin et al., 2023",
    title: "Language models don't always say what they think: Unfaithful explanations in chain-of-thought prompting",
    venue: "NeurIPS 2023",
    finding: "Chain-of-Thought の説明は、予測を実際に左右した要因を忠実に反映するとは限らない。",
  },
  zhang2024truthx: {
    cite: "Zhang et al., 2024（TruthX）",
    title: "TruthX: Alleviating hallucinations by editing large language models in truthful space",
    venue: "ACL 2024",
    finding: "真実の振る舞いと欺瞞的な振る舞いに対応する表現空間で活性化を編集する方法を検討した。",
  },
  binder2025: {
    cite: "Binder et al., 2025",
    title: "Looking inward: Language models can learn about themselves by introspection",
    venue: "ICLR 2025",
    finding: "自分の将来の振る舞いを予測させる課題で、モデルが自分に固有の情報に特権的にアクセスできる可能性を調べた。",
  },
  lindsey2026: {
    cite: "Lindsey, 2026",
    title: "Emergent introspective awareness in large language models",
    venue: "arXiv",
    finding: "既知の概念に対応する表現を活性化に直接注入し、モデルがその内部操作を報告できるかを調べた。",
  },
  martorell2026: {
    cite: "Martorell & Bianchi, 2026",
    title: "Quantitative introspection in language models: Tracking emotive states across conversation",
    venue: "arXiv",
    finding: "プローブで定義した内部状態と数値の自己報告の関係を分析した。貪欲デコードの報告が少数の値に潰れても、分布やロジットに基づく測定なら内部状態との対応が見えるかを調べた。",
  },
  singh2026: {
    cite: "Singh et al., 2026",
    title: "Can LLMs introspect? A reality check",
    venue: "arXiv",
    finding: "こうした現象を本当の内省と解釈するには、表層の情報では説明できない特権的アクセスと、内部表現についての二次的な計算とを、より注意深く区別する必要があると論じた。",
  },
  sharma2024: {
    cite: "Sharma et al., 2024",
    title: "Towards understanding sycophancy in language models",
    venue: "ICLR 2024",
    finding: "人のフィードバックで訓練したアシスタントの迎合（sycophancy）を分析し、振る舞いが人の好みに合う応答へ寄ることを示した。",
  },
  ferrando2025: {
    cite: "Ferrando et al., 2025",
    title: "Do I know this entity? Knowledge awareness and hallucinations in language models",
    venue: "ICLR 2025",
    finding: "Base モデルで見つけた実体認識に関わる表現の方向が、チャット調整後のモデルでは拒否の振る舞いに因果的に効くことを示した。チャット調整が既存の仕組みを別の出力方針に転用しうることを示唆する。",
  },
};

// ---------------------------------------------------------------- 研究の系統（付録 B の節に対応）
export const LINES = [
  {
    id: "support",
    sec: "B.1",
    title: "心理支援のための会話 AI と、人–AI の依存",
    works: ["li2023a", "luo2025", "laestadius2024", "fang2025", "weidinger2022"],
    shown: "会話 AI は心理支援に広く使われ、その用途は話し相手や人間関係にまで広がっている。一方で、AI に感情や欲求があるとみなすことによる情緒的依存など、やりとりそのものから生じるリスクがある。",
    open: "支援に役立つ能力を残したまま過剰な依存や関与を抑える仕組みが求められるが、それをモデルの内部計算の「どこで・どのように」かければよいかの機構的な理解はまだない。",
  },
  {
    id: "empathy",
    sec: "B.2",
    title: "心理学における認知的共感と情動的共感",
    works: ["davis1983", "decety2004", "singer2009", "shamay2011", "himichi2017"],
    shown: "共感は単一の能力ではなく、他者の視点・感情・心的状態を理解する認知的共感と、他者の感情に対して自分が情動的に反応する情動的共感などからなる多次元の構成概念である。",
    open: "本研究の Reader（読者予測）と Self（自己報告）の区別は、この区別に着想を得ている。ただし Reader = 人の認知的共感、Self = 人の情動的共感とはみなさない（計算上の操作的定義として扱う）。",
  },
  {
    id: "behavior",
    sec: "B.3",
    title: "共感的 AI と、LLM の共感の行動評価",
    works: ["haladjian2016", "montemayor2022", "yu2025", "zhang2025ux", "ayers2023", "elyoseph2023", "huang2023"],
    shown: "哲学・概念面では、AI による共感のシミュレーションと人の体験を区別する議論がある。実証面では、LLM が共感的に見える高度な応答を生成できることが、医師との比較、感情認識尺度、共感尺度、感情喚起場面などで示されている。",
    open: "どれも最終的な出力の水準での評価である。行動が似ていることは仕組みが同じことを意味しない（Behavioral similarity ≠ Mechanistic identity）。出力だけでは、内部表現や因果の仕組みはわからない。",
  },
  {
    id: "repr",
    sec: "B.4",
    title: "LLM 内部の感情に関わる表現",
    works: ["dipalma2025", "tak2025", "zhangzhong2025", "reichman2026", "wu2026", "banayeeanzade2026"],
    shown: "感情極性・感情の情報は隠れ状態から線形にデコードでき、層やトークン位置に沿った構造、Valence・Arousal に対応する低次元の幾何をもつ。感情に関わる方向への介入で出力を変えられる。",
    open: "感情の情報が内部に表現され、介入で出力が変わることはわかってきた。しかし、同じ表現が異なる感情課題（他者の感情の推定と、自分についての報告）で共有され、因果的に使われているかは明らかでない。",
  },
  {
    id: "causal",
    sec: "B.5",
    title: "デコード可能性・因果介入・内生的関連性",
    works: ["hewitt2019", "li2023b", "tak2025", "banayeeanzade2026"],
    shown: "デコードできることは、その情報が使われていることを意味しない。方向を注入して出力が変わることは「十分性」の証拠になりうる。",
    open: "十分性と、介入しない自然な処理の中でその表現が実際に動員され使われているか（内生的関連性）は別の問題である。本研究は デコード可能性 → 十分性 → 内生的関連性 の 3 段階を区別して検定する。",
  },
  {
    id: "dissoc",
    sec: "B.6",
    title: "内部の情報と表層の出力の乖離（感情以外の領域）",
    works: ["burns2022", "turpin2023", "li2023b", "zhang2024truthx"],
    shown: "内部に表現された情報は、モデルが最終的に出す報告や説明と一致するとは限らない。真実性に関わる内部表現に介入して出力を変える研究もある。",
    open: "感情に固有の研究ではないが、「内部の情報 ≠ 表層の報告」という区別を支える。表現があるかだけでなく、それが出力の生成に因果的に関わっているかを調べる必要がある。",
  },
  {
    id: "introspect",
    sec: "B.7",
    title: "自己報告と LLM の内省",
    works: ["binder2025", "lindsey2026", "martorell2026", "singh2026"],
    shown: "モデルが自分について出す報告と内部状態の関係が、内省（introspection）の研究として直接調べられ始めている。分布やロジットに基づく測定で、内部状態と数値の自己報告の対応が見えることもある。",
    open: "これを本当の内省とみなせるかには議論がある。本研究はこの論争に決着をつけるものではなく、Self から主観的な感情を推論することもしない。Self は「モデルが自分について出す感情の報告」という操作的な変数として扱う。",
  },
  {
    id: "posttrain",
    sec: "B.8",
    title: "事後学習による表現–報告の関係の再編",
    works: ["sharma2024", "ferrando2025"],
    shown: "事後学習による振る舞いの変化は、内部情報の獲得や喪失だけでなく、既存の表現の使われ方や出力方針への対応づけの変化からも生じうる。",
    open: "Base と Instruct の違いを「表現がある／消える」の二択に還元すべきではない。表現の幾何、Reader と Self の表現共有、因果的に効く層、表層の報告への対応づけ、のどれが変わるかを分けて調べる必要がある。",
  },
];

// 付録 B.9 の整理（先行研究で示されてきたこと / 残っている問い）
export const ESTABLISHED = [
  "LLM は共感的・情動的に見える振る舞いを生成できる",
  "感情に関する情報は隠れ状態からデコードできる",
  "感情の表現は構造化された幾何をもちうる",
  "内部の活性化への介入で、感情に関する出力を変えられる",
  "内部の表現は表層の報告と一致するとは限らない",
  "内部状態と自己報告の対応が観察されることがある",
];
export const OPEN_QUESTIONS = [
  "同じ刺激に対して、他者の感情を推定する過程と、モデル自身についての感情の報告をする過程は、内部の情報・表現の幾何・因果の経路をどこまで共有しているか",
  "その関係は、Base から Instruct への事後学習に伴ってどう再編されるか",
  "自己報告への因果的な影響は、どの層・生成のどの段階で現れるか",
];

// ---------------------------------------------------------------- 研究マップ
// 行 = 何についての研究か、列 = 証拠の水準（付録 B.5 の区別に「行動」を加えたもの）。
// 配置は付録 B の記述をもとにデモ用に整理したもの。空セルは「付録 B で挙げた文献には該当なし」を意味する。
export const MAP_COLS = [
  { id: "behav", label: "行動", sub: "出力・評定・尺度" },
  { id: "decode", label: "表現", sub: "デコード・幾何" },
  { id: "suff", label: "介入（十分性）", sub: "方向を足すと出力が動くか" },
  { id: "endo", label: "内生的関連性", sub: "自然な処理で実際に使われているか" },
];

export const MAP_ROWS = [
  {
    id: "other",
    label: "刺激・他者の感情",
    sub: "感情の推定・表現・制御",
    cells: {
      behav: ["ayers2023", "elyoseph2023"],
      decode: ["dipalma2025", "tak2025", "zhangzhong2025", "reichman2026", "wu2026"],
      suff: ["tak2025", "wu2026", "banayeeanzade2026"],
      endo: [],
    },
  },
  {
    id: "self",
    label: "モデル自身についての報告",
    sub: "自己報告・内省",
    cells: {
      behav: ["huang2023", "binder2025"],
      decode: ["martorell2026"],
      suff: ["lindsey2026"],
      endo: [],
    },
  },
  {
    id: "both",
    label: "他者の推定 ↔ 自己報告の関係",
    sub: "同じ刺激で 2 つの過程を比べる",
    highlight: true,
    cells: {
      behav: ["yu2025"],
      decode: [],
      suff: [],
      endo: [],
    },
    study: {
      behav: "① 行動: 同一刺激の Reader と Self の共変動（rΔ）",
      decode: "② 表現: 同じ座標か（転用・Procrustes・RSA）",
      suff: "② 移植の特異性、④ 十分性・特異性（ランダム／直交方向と比較）",
      endo: "④ 内生的関連性（方向の除去）、層 × 生成段階",
    },
  },
  {
    id: "post",
    label: "事後学習による再編",
    sub: "Base ↔ Instruct",
    cells: {
      behav: ["sharma2024"],
      decode: [],
      suff: ["ferrando2025"],
      endo: [],
    },
    study: {
      decode: "③ 表現の幾何（Procrustes 歪み）、デコード精度のピーク深さ",
      suff: "③ Recovery AUC（Base の表現を Instruct に移植）",
    },
  },
  {
    id: "nonaffect",
    label: "参考: 感情以外の内部情報と出力",
    sub: "潜在知識・忠実性・真実性",
    cells: {
      behav: ["turpin2023"],
      decode: ["burns2022"],
      suff: ["li2023b", "zhang2024truthx"],
      endo: [],
    },
  },
];

// マップに置かない文献（理論・方法・心理学・応用の動機）
export const MAP_OFFGRID = [
  { label: "理論・概念", works: ["haladjian2016", "montemayor2022", "singh2026", "hewitt2019"] },
  { label: "心理学の共感", works: ["davis1983", "decety2004", "singer2009", "shamay2011", "himichi2017"] },
  { label: "応用の動機（心理支援・依存）", works: ["li2023a", "luo2025", "laestadius2024", "fang2025", "weidinger2022", "zhang2025ux"] },
];

// ---------------------------------------------------------------- 先行研究との違い（論文 §1・§2・付録 B・§3）
export const NOVELTY = [
  {
    aspect: "何を比べるか",
    prior: "感情の推定・表現・制御か、モデルの自己報告・内省か、のどちらか一方を対象にすることが多い",
    study: "同じ刺激に対する Reader（読者の感情の予測）と Self（自己報告）を、会話履歴を共有せずに別々に測り、対にして比べる（対応刺激デザイン）",
  },
  {
    aspect: "共感の行動評価との関係",
    prior: "共感尺度や評価者の判断など、出力の水準で共感的に見えるかを評価する",
    study: "行動の対応（①）を出発点にして、それが表現の共有・因果的な利用にまで及ぶかを調べる",
  },
  {
    aspect: "証拠の水準",
    prior: "デコードできる、または方向を足すと出力が動く（十分性）ことを示す",
    study: "デコード可能性 → 表現の共有 → 十分性 → 特異性 → 内生的関連性 を分けて検定する。ランダム方向・直交方向・話題分類の統制と、事前に決めた閾値（State Induction Gate）で判定する",
  },
  {
    aspect: "測り方",
    prior: "生成した応答や評定尺度で測る研究が多い（分布・ロジットに基づく測定は Martorell & Bianchi, 2026 も検討）",
    study: "81（または 729）通りの候補 JSON の条件付き尤度から分布と期待値を求める。生成の揺れに左右されず、小さな変位も測れる",
  },
  {
    aspect: "事後学習",
    prior: "事後学習による振る舞いの変化（迎合など）や、Base の方向がチャットモデルで別の働きをする例が報告されている",
    study: "4 ファミリーの Base–Instruct 対で、表現の幾何・課題間の共有・因果のプロファイル・出力への読み出しのどれが変わるかを分けて比べる。プロンプト形式の差は matched-plain 条件で切り分ける",
  },
  {
    aspect: "どこで・いつ効くか",
    prior: "層やトークン位置ごとの表現の構造は調べられている",
    study: "自己報告への因果的な影響を、層 × 生成段階（JSON の各位置）で追い、読み取りやすい層と効く層が一致するかを調べる",
  },
  {
    aspect: "応用の動機",
    prior: "心理支援 AI の有用性やリスク（依存など）は、主に利用者側・出力側から論じられている",
    study: "選択的な心理ガードレールの設計に向けて、モデル内部のどこを狙えるかの機構的な土台をつくる",
  },
];
