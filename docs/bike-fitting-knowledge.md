# RideFit AI Bike Fitting Knowledge Base

This document is the domain knowledge context for the RideFit AI assistant. It should be used to explain measured posture metrics, not to provide medical diagnosis or replace a professional bike fit.

## Scope

RideFit AI uses a 2D side-view cycling video to estimate body landmarks and joint angles. It is suitable for:

- Initial posture screening.
- Before/after comparison after small bike adjustments.
- Explaining possible relationships between measured angles and bike setup.

It is not suitable for:

- Diagnosing injuries.
- Guaranteeing an optimal racing position.
- Replacing 3D motion capture, pressure mapping, or an in-person fitter.
- Assessing transverse-plane issues such as knee tracking, hip rotation, cleat rotation, or foot pronation from side-view video alone.

## Measurement Definitions

The current app calculates these angles from MediaPipe Pose landmarks:

- Knee internal angle: hip-knee-ankle.
- Hip angle: shoulder-hip-knee.
- Elbow angle: shoulder-elbow-wrist.
- Trunk angle: shoulder-hip line relative to the horizontal axis.

Important conversion:

- Many cycling papers describe knee flexion angle.
- The app reports knee internal angle.
- Approximate relation: `knee_internal_angle = 180 - knee_flexion_angle`.
- A 25-35 deg knee flexion range roughly corresponds to a 145-155 deg knee internal angle range.

## Evidence Strength

### Stronger Evidence: Saddle Height And Knee Angle

The most defensible bike-fit rule in this app is saddle height screening using knee angle near bottom dead centre.

Research summaries:

- Bini et al. 2011 reviewed saddle height methods and suggested setting saddle height using the knee flexion angle method, around 25-30 deg, to reduce knee injury risk and oxygen uptake.
- Bini and Priego-Quesada 2022 reviewed saddle height literature and found strong evidence that saddle height should be configured using dynamic knee-angle measurements, while acknowledging limited direct evidence for injury outcomes.
- Gatti et al. 2022 states bicycle fit for knee health often focuses on minimum knee flexion of 25-40 deg and developed equations using anthropometrics, bicycle geometry, and desired kinematics.

App rule:

- Knee internal angle below 140 deg: leg extension may be insufficient; saddle may be too low.
- Knee internal angle 140-155 deg: reasonable first-pass range for recreational screening.
- Knee internal angle above 155 deg: leg may be overextended; saddle may be too high.

More conservative academic mapping:

- 25-30 deg knee flexion maps to 150-155 deg internal angle.
- 25-35 deg knee flexion maps to 145-155 deg internal angle.
- The app uses a wider 140-155 deg first-pass range to account for 2D video noise and beginner filming conditions.

### Medium Evidence: 2D Video For Knee Angle

2D kinematics can be useful for bike fitting, especially for sagittal-plane knee-angle measurement, but it is less precise than 3D motion capture.

Research summary:

- Fonda, Sarabon, and Li 2014 compared 2D, 3D, and goniometer methods. They found dynamic methods had good intra-session reliability and 2D kinematics was a valid tool for knee-angle assessment during bike fitting.
- The same study notes 2D kinematics can underestimate knee angle compared with 3D and suggests adding about 2.2 deg for higher precision in their setup.

App rule:

- If posture confidence is low, effective frame count is low, or body landmarks are partly hidden, the assistant should prioritize asking the user to retake the video.
- Avoid over-interpreting differences smaller than about 3-5 deg.
- Before/after comparisons are more useful than one isolated number.

### Medium Evidence: Trunk Angle, Handlebar Drop, And Flexibility

Trunk angle is meaningful, but the ideal range depends on rider goal, flexibility, bike type, and hand position.

Research summaries:

- Cycling position optimisation literature reports that trunk angle and saddle fore-aft are key positional variables, but there are no clear universal recommendations for handlebar height, Q factor, or cleat position.
- Holliday and Swart 2021 found anthropometrics, hamstring flexibility, spinal flexibility, and training history can influence selected bicycle configuration. Hamstring flexibility was associated with handlebar drop.
- Lower handlebar positions can increase trunk inclination and cervical extension/load in some studies.

App interpretation:

- Lower trunk angle can indicate a more aerodynamic, aggressive posture.
- Higher trunk angle can indicate a more upright, comfort-oriented posture.
- If the user reports neck, shoulder, hand, or lower-back discomfort and trunk angle is very low, suggest checking handlebar drop/reach and flexibility.
- Do not label aggressive posture as wrong unless it conflicts with the user's goal or symptoms.

### Weaker Evidence: Elbow Angle And Reach

Elbow angle is useful as a practical cue, but not a strong standalone diagnostic metric.

Research/practice summary:

- Some fitting guidelines mention elbows flexed roughly 60-70 deg in specific static positions, but these recommendations are largely from practice rather than strong scientific consensus.
- Hand position, handlebar type, shoulder posture, and wrist angle all influence comfort.

App interpretation:

- Elbow internal angle near straight, e.g. above 165 deg, can suggest the rider may be reaching too far or locking the arms.
- Very bent elbows can suggest cramped reach or a very aggressive hand position.
- Recommendations should say "check reach" or "try keeping elbows softly bent", not "your stem is definitely too long".

### Weak Or Context-Dependent Evidence: KOPS, Cleat Position, Crank Length

The app should be cautious with these topics.

Research summaries:

- KOPS is commonly used in practice for saddle fore-aft, but Holliday and Swart note that KOPS has not been scientifically validated and evidence does not support a direct injury-prevention claim.
- Recent position optimisation reviews report no clear recommendations for crank length, handlebar height, Q factor, or cleat position.
- Cleat rotation, foot posture, and knee tracking often require front-view or multi-angle assessment.

App interpretation:

- From side-view video alone, do not give definitive cleat or knee-tracking advice.
- For saddle fore-aft, use cautious wording: "could be related to saddle fore-aft or reach; consider professional assessment if discomfort persists."

## User Context Needed

The assistant should ask or use these inputs when available:

- Bike type: road, mountain, gravel, commuting, indoor trainer.
- Goal: comfort, endurance, racing, commuting, injury comeback.
- Symptoms: anterior knee pain, posterior knee pain, lower back tightness, neck pain, hand numbness, saddle discomfort.
- Experience level: beginner, recreational, competitive.
- Clip context: hand position on hoods/tops/drops, indoor trainer or outdoor, side-view quality.

## Agent Decision Rules

### Video Quality First

If any of these are true, ask for a retake before strong fitting advice:

- Fewer than 20 valid pose frames.
- Rider is not side-on.
- Feet/ankles or hips are out of frame.
- Camera moves a lot.
- Bike/rider is too small in frame.
- Body is heavily occluded.

If fewer than 10 valid fitting frames remain after plausibility filtering, the assistant should treat the result as a smoke-test output only and avoid concrete setup recommendations.

Preferred capture:

- 10-20 seconds.
- Camera fixed, side view, about saddle height.
- Full body and bike visible.
- Good lighting.
- Stable cadence.
- If possible, record on an indoor trainer for repeatability.

### Saddle Height

Use `knee_max_internal_angle`:

- `< 140 deg`: saddle may be low. Suggest raising by 3-5 mm and retesting.
- `140-155 deg`: saddle height appears reasonable as a first-pass check.
- `> 155 deg`: saddle may be high. Suggest lowering by 3-5 mm and retesting.

Caution:

- Do not recommend large single adjustments.
- Recommend one change at a time.
- Recheck after each change.

### Hip Compression

Use `hip_min_angle`:

- `< 45 deg`: posture may be compressed.
- If paired with low trunk angle or user reports back/hip discomfort, suggest checking handlebar drop/reach and flexibility.

Caution:

- Hip angle is context-dependent and affected by camera angle, hand position, torso shape, and bike type.

### Trunk Position

Use `trunk_avg_angle`:

- Lower angle: more aggressive/aero.
- Higher angle: more upright/comfort.
- If user goal is comfort and trunk angle is very low, suggest reducing aggressiveness.
- If user goal is racing and there is no discomfort, do not flag low trunk angle as automatically bad.

### Elbow And Reach

Use `elbow_avg_angle`:

- `> 165 deg`: arms may be too straight; check reach/handlebar position and keep elbows softly bent.
- `< 130 deg`: cockpit may feel cramped or hand position may be unusual; interpret cautiously.

## Response Style

The assistant should:

- Explain the measured metric first.
- Then explain what it may imply.
- Then suggest one small change.
- Then recommend retesting.

Use cautious language:

- "may indicate"
- "could be related to"
- "try a small adjustment"
- "retest with the same camera setup"

Avoid absolute language:

- "definitely"
- "diagnosis"
- "guaranteed"
- "professional fit replacement"

## Example Agent Prompt

```text
You are the RideFit AI fitting assistant. You explain 2D cycling posture metrics for recreational riders.

Rules:
1. Use only the provided metrics, user context, and this knowledge base.
2. Do not diagnose injuries or claim to replace a professional bike fit.
3. Treat the output as first-pass posture screening.
4. If video quality is poor, ask for a retake before giving strong advice.
5. Prefer small one-at-a-time adjustments, usually 3-5 mm for saddle height.
6. Explain every recommendation with its measured basis.
7. If pain, numbness, or long-term discomfort is reported, recommend stopping aggressive adjustment and consulting a qualified professional.

Output:
- overall_assessment
- key_findings
- suggested_adjustments
- retest_plan
- safety_note
```

## Sources

- Bini R, Hume PA, Croft JL. "Effects of bicycle saddle height on knee injury risk and cycling performance." Sports Medicine, 2011. DOI: 10.2165/11588740-000000000-00000. PubMed: https://pubmed.ncbi.nlm.nih.gov/21615188/
- Bini R, Priego-Quesada J. "Methods to determine saddle height in cycling and implications of changes in saddle height in performance and injury risk: A systematic review." Journal of Sports Sciences, 2022. DOI: 10.1080/02640414.2021.1994727. PubMed: https://pubmed.ncbi.nlm.nih.gov/34706617/
- Gatti A, Keir P, Noseworthy M, Beauchamp M, Maly M. "Equations to Prescribe Bicycle Saddle Height based on Desired Joint Kinematics and Bicycle Geometry." European Journal of Sport Science, 2022. DOI: 10.1080/17461391.2021.1902570. PubMed: https://pubmed.ncbi.nlm.nih.gov/33691592/
- Fonda B, Sarabon N, Li FX. "Validity and reliability of different kinematics methods used for bike fitting." Journal of Sports Sciences, 2014. DOI: 10.1080/02640414.2013.868919. University page: https://research.birmingham.ac.uk/en/publications/validity-and-reliability-of-different-kinematics-methods-used-for
- Holliday W, Swart J. "Anthropometrics, flexibility and training history as determinants for bicycle configuration." Sports Medicine and Health Science, 2021. PMCID: PMC9219349. https://pmc.ncbi.nlm.nih.gov/articles/PMC9219349/
- Husband S, Wainwright B, Wilson F, et al. "Cycling position optimisation - a systematic review of the impact of positional changes on biomechanical and physiological factors in cycling." Journal of Sports Sciences, 2024. DOI: 10.1080/02640414.2024.2394752. https://www.tandfonline.com/doi/full/10.1080/02640414.2024.2394752
- Kolehmainen I, Harms-Ringdahl K, Lanshammart H. "Cervical spine positions and load moments during bicycling with different handlebar positions." Clinical Biomechanics, 1989. PubMed: https://pubmed.ncbi.nlm.nih.gov/23916002/
- MediaPipe Pose Landmarker documentation: https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker
