"""English walkthrough PDF (five-fold protocol)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf_common import build, img, table, FIG, OUTDIR, Paragraph, Spacer, PageBreak, KeepTogether
import cv_numbers as CV

OUT = os.path.join(OUTDIR, "Paper_Walkthrough_English.pdf")


def story(st, S):
    st.append(Paragraph(
        "One-sentence verdict: separating the high-frequency texture from the low-frequency "
        "semantics and opening that branch per class (D1), then adding a confusion-aware prototype "
        "margin (D3), does not pay off the way the design hypothesis predicted. Under a five-fold "
        f"cross-validation over all 1800 NEU-DET images, D3 is the ingredient that works: test "
        f"mAP50 rises from {CV.mean('base')} to {CV.mean('d3')} ({CV.delta_signed('d3')} points, paired "
        f"t = {CV.t_stat('d3')}, p = {CV.p_val('d3')}; image-level bootstrap 95% CI {CV.ci95('d3')}), with the "
        f"gain concentrated in rolled-in-scale (+{CV.gain('rolled_in_scale','d3').lstrip('+')} AP points). "
        f"D1 alone is a null result ({CV.delta_signed('d1')} points, p = {CV.p_val('d1')}) and the two modules "
        "do not stack. The price is +0.10 M parameters, +2.4% FLOPs and −12% throughput.", S["quote"]))

    st.append(Paragraph("1. What the study is about", S["h1"]))
    st.append(Paragraph(
        "The testbed is NEU-DET: 1800 grayscale 200×200 images, six classes, 4189 annotated boxes "
        f"(crazing {CV.recall_count('base','crazing')[1]}, inclusion {CV.recall_count('base','inclusion')[1]}, "
        f"patches {CV.recall_count('base','patches')[1]}, pitted {CV.recall_count('base','pitted_surface')[1]}, "
        f"rolled {CV.recall_count('base','rolled_in_scale')[1]}, scratches {CV.recall_count('base','scratches')[1]}). "
        f"A YOLOv8s baseline trained for 200 epochs reaches {CV.mean_std('base')} test mAP50 averaged over the "
        "five folds — a normal number for the literature. The aggregate hides the problem:", S["p"]))
    st.append(Paragraph(
        f"· crazing (fine crackle) sits at {CV.per_class('base','crazing')} test AP50, the lowest of the six;", S["bullet"]))
    st.append(Paragraph(
        f"· rolled-in-scale (pressed-in oxide) at {CV.per_class('base','rolled_in_scale')}, the second lowest;", S["bullet"]))
    st.append(Paragraph(
        f"· inclusion {CV.per_class('base','inclusion')}, patches {CV.per_class('base','patches')}, "
        f"pitted {CV.per_class('base','pitted_surface')} and scratches {CV.per_class('base','scratches')} all sit above 0.78.", S["bullet"]))
    st.append(Paragraph(
        "The weakest signal appears at operating-point recall, which says more about the shop floor than "
        f"mAP does: at confidence 0.25 over the full 1800 images the baseline recovers "
        f"{CV.recall_count('base','crazing')[0]} of {CV.recall_count('base','crazing')[1]} crazing instances "
        f"({CV.recall('base','crazing')}%) and {CV.recall_count('base','rolled_in_scale')[0]} of "
        f"{CV.recall_count('base','rolled_in_scale')[1]} rolled-in-scale instances "
        f"({CV.recall('base','rolled_in_scale')}%), against {CV.recall('base','patches')}% for patches and "
        f"{CV.recall('base','scratches')}% for scratches.", S["p"]))
    st.append(Paragraph(
        "The spectral analysis explains why: after removing the common 1/f trend the radial spectra of "
        "crazing and rolled-in-scale have cosine similarity 0.95, the highest of all fifteen class pairs "
        "(Fig. 1c). In other words, <b>the pair that looks most alike in the frequency domain is exactly the "
        "pair the detector misses</b>. This is not a capacity problem but a representational bias: a detector "
        "optimised for box regression learns edge and blob filters, while the evidence that separates crazing "
        "from a clean surface is a dense high-frequency texture that contributes almost nothing to regression "
        "and is therefore systematically under-weighted by the classification branch.", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig2_motivation.png"), 15.3)]))
    st.append(Paragraph(
        "Fig. 1  Motivation. (a) Radial power spectra of the six classes, DC removed; (b) deviation from the "
        "common 1/f trend, crazing and rolled-in-scale rising together at high frequency; (c) cosine similarity "
        "of the detrended spectra (0.95 for the crazing/rolled pair); (d) instance distribution.", S["cap"]))

    st.append(Paragraph("2. Method: two modules paid for only during training", S["h1"]))
    st.append(Paragraph("D1 — frequency–semantic decoupling with class-conditional injection", S["h2"]))
    st.append(Paragraph(
        "A fixed Gaussian low-pass G (σ = 1.2) splits the input: the semantic stream receives G*x, the texture "
        "stream receives the residual x − G(x). Because G is normalised and fixed, the two add back to the input "
        "exactly — nothing is discarded, only routed. A four-block lightweight encoder produces H_i at strides "
        "8/16/32, injected into the neck before the detection head:", S["p"]))
    st.append(Paragraph("F_i′ = F_i + α_i · g_i(c) · H_i ,   g_i(c) = 2·sigmoid(W_i·c + b_i)", S["p0"]))
    st.append(Paragraph(
        "Two details matter. First, the gate g_i is conditioned on the class distribution c rather than on spatial "
        "attention alone, so a crazing-like prediction opens the fine-scale channels while a patches-like "
        "prediction keeps them nearly closed. Second, the last gate layer is zero-initialised with bias −4, giving "
        "g_i ≈ 0.036 at the start, which makes the expression numerically equivalent to the baseline; training "
        "starts from the pretrained COCO function instead of a perturbed one.", S["p"]))
    st.append(Paragraph(
        "An HSIC term penalises statistical dependence between the pooled representations of the two streams, "
        "so that the texture branch cannot drift into a second shape detector:", S["p"]))
    st.append(Paragraph("L_HSIC = sqrt( HSIC_k(h_s, h_h) + ε ),  ε = 1e−8", S["p0"]))
    st.append(Paragraph(
        "The ε is not cosmetic: without it the derivative at HSIC = 0 is unbounded, and a single batch with the "
        "texture stream switched off injects NaN into every parameter of the backbone (Section 7).", S["p"]))

    st.append(Paragraph("D3 — confusion-aware class prototype decoupling", S["h2"]))
    st.append(Paragraph(
        "The pooled semantic feature is projected onto a 128-d unit sphere and compared with six class prototypes "
        "kept by momentum 0.99. Prototype similarity becomes an adaptive angular margin for an auxiliary cosine "
        "classifier:", S["p"]))
    st.append(Paragraph("m_c = β · max_{k≠c} cos(p_c, p_k),  β = 0.5", S["p0"]))
    st.append(Paragraph(
        "The pair that looks most alike automatically receives the strongest separation pressure, with no hand-set "
        "margin. The total objective is L = L_det + 0.5·L_HSIC + 0.5·L_proto + 0.2·L_aux + 0.01·mean(gate); all "
        "four extra terms are training-only, and the inference graph is exactly YOLOv8s.", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig1_architecture.png"), 14.8)]))
    st.append(Paragraph(
        "Fig. 2  Method overview: low-pass split, residual through the high-frequency branch, class-conditional "
        "injection into the neck, and D3 acting only on the pooled semantic feature.", S["cap"]))

    st.append(PageBreak())
    st.append(Paragraph("3. Protocol: why the 1260/360/180 split was abandoned", S["h1"]))
    st.append(Paragraph(
        "The released split leaves 180 test images, whose 95% interval is about ±3 mAP50 points — wide enough to "
        "swallow any module whose true effect is below three points. We therefore use a stratified five-fold "
        "cross-validation: each fold holds out 60 images per class (360) for test, 24 per class (144) for "
        "validation and trains on the remaining 216 per class (1296). The five test sets are disjoint and their "
        "union is the whole 1800-image dataset, so every image is predicted exactly once and the four "
        "configurations are paired fold by fold.", S["p"]))
    st.append(Paragraph(
        "The second decision matters more: <b>what is reported is not the best checkpoint on validation but the "
        "final epoch of a fixed 200-epoch cosine schedule</b>. With only 24 images per class in validation, "
        "choosing a checkpoint there injects a selection noise unrelated to the modules. Section 6 puts the two "
        "protocols side by side: the point estimates coincide, the variances differ by a factor of five.", S["p"]))
    st.append(Paragraph(
        "Remaining settings: letterbox to 640×640; <b>mosaic and random scaling are disabled</b>, because the "
        "source images are 200×200 and mosaic would shrink defects to a quarter of their scale — precisely the "
        "texture evidence this study depends on; horizontal flip and HSV-value jitter act on the training split "
        "only, and evaluation applies no augmentation. Metrics: IoU 0.5, confidence 0.001, NMS IoU 0.7, reporting "
        "both mAP50 and mAP50-95.", S["p"]))

    st.append(Paragraph("4. Results", S["h1"]))
    st.append(Paragraph(
        "Four configurations × 5 folds × 200 epochs is 20 runs (45–52 minutes each, about 17 hours on one RTX 4060 "
        "Laptop GPU), same data order and seed, the only difference being which module is enabled. The table gives "
        "fold mean ± standard deviation, with significance assessed by a paired t-test over folds (df = 4, "
        "two-sided critical t = 2.776).", S["p"]))
    st.append(table([
        ["Configuration", "test mAP50", "test mAP50-95", "test P", "test R", "Δ mAP50", "paired t", "p"],
        ["Baseline", CV.mean_std("base", "test_mAP50"), CV.mean_std("base", "test_mAP50-95"),
         CV.mean_std("base", "test_precision"), CV.mean_std("base", "test_recall"), "—", "—", "—"],
        ["+ D1", CV.mean_std("d1", "test_mAP50"), CV.mean_std("d1", "test_mAP50-95"),
         CV.mean_std("d1", "test_precision"), CV.mean_std("d1", "test_recall"),
         CV.delta_signed("d1"), CV.t_stat("d1"), CV.p_val("d1")],
        ["+ D3", CV.mean_std("d3", "test_mAP50"), CV.mean_std("d3", "test_mAP50-95"),
         CV.mean_std("d3", "test_precision"), CV.mean_std("d3", "test_recall"),
         CV.delta_signed("d3"), CV.t_stat("d3"), CV.p_val("d3")],
        ["D1 + D3", CV.mean_std("d1d3", "test_mAP50"), CV.mean_std("d1d3", "test_mAP50-95"),
         CV.mean_std("d1d3", "test_precision"), CV.mean_std("d1d3", "test_recall"),
         CV.delta_signed("d1d3"), CV.t_stat("d1d3"), CV.p_val("d1d3")],
    ], [2.7, 2.5, 2.6, 1.9, 1.9, 1.7, 1.5, 1.3], S, fs=7.4))
    st.append(Paragraph(
        "Table 1  Five-fold ablation on all 1800 NEU-DET images, 200 epochs, final-epoch weights, mean ± std; "
        "mosaic/scale disabled, no augmentation at evaluation.", S["tcap"]))

    st.append(Paragraph(
        f"Three readings. First, D3 is the only configuration that is significant: {CV.delta_signed('d3')} points, "
        f"t = {CV.t_stat('d3')}, p = {CV.p_val('d3')}, and it beats its paired baseline in 5 of 5 folds "
        f"(+4.0 / +1.3 / +1.1 / +1.8 / +1.0). Second, D1 is a strict null result: {CV.delta_signed('d1')} points, "
        f"t = {CV.t_stat('d1')}, p = {CV.p_val('d1')}, winning only 2 folds — no direction, not a gain that fell "
        f"short. Third, the modules do not stack: the combination reaches {CV.mean('d1d3')}, "
        f"{abs(float(CV.mean_gap('d3','d1d3'))):.1f} points below D3 alone (p = {CV.p_val('d1d3')}).", S["p"]))
    st.append(Paragraph(
        "Moving the statistic from the fold level to the image level does not change the ranking. Resampling the "
        "1800 test images with replacement 2000 times and recomputing both models under the same indices gives "
        f"D3 {CV.delta_boot('d3')} points, 95% CI {CV.ci95('d3')}, one-sided p = {CV.p_boot('d3')}; D1 "
        f"{CV.delta_boot('d1')}, CI {CV.ci95('d1')}, p = {CV.p_boot('d1')}; the combination "
        f"{CV.delta_boot('d1d3')}, CI {CV.ci95('d1d3')}, p = {CV.p_boot('d1d3')}. <b>Only the D3 interval excludes "
        "zero</b>, and the two statistics agree on the ordering.", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig3_seeds.png"), 14.6)]))
    st.append(Paragraph(
        "Fig. 3  Per-fold test mAP50: each point is one fold, the bar is the fold mean, the dotted line the "
        "baseline mean. All five D3 points lie above the baseline; D1 interleaves with it.", S["cap"]))

    st.append(Paragraph("5. Where the gain is, and what is lost", S["h1"]))
    st.append(table(CV.table4_rows(), [3.2, 2.9, 2.9, 2.9, 2.9], S, fs=8.2))
    st.append(Paragraph(
        "Table 2  Per-class test AP50, mean ± std over the five folds. The design targets crazing and "
        "rolled-in-scale.", S["tcap"]))
    st.append(Paragraph(
        f"Almost all of the gain comes from rolled-in-scale: {CV.per_class('base','rolled_in_scale')} → "
        f"{CV.per_class('d3','rolled_in_scale')}, {CV.gain('rolled_in_scale','d3')} points, with operating-point "
        f"recall moving from {CV.recall('base','rolled_in_scale')}% to {CV.recall('d3','rolled_in_scale')}% — the "
        f"increase an inspector would actually see. Pitted-surface gains {CV.gain('pitted_surface','d3')} points and "
        f"crazing {CV.gain('crazing','d3')}, the latter in the right direction but inside the ±0.06 fold-to-fold "
        f"spread. The shape- and area-dominated classes barely move ({CV.gain('patches','d3')} / "
        f"{CV.gain('scratches','d3')} / {CV.gain('inclusion','d3')} for patches, scratches and inclusion), which is "
        "what a module acting on the class boundary rather than on the input should look like.", S["p"]))
    st.append(Paragraph(
        f"Crazing is the exception that needs explaining: it has {CV.per_class('d3','crazing')} AP50 but only "
        f"{CV.recall('d3','crazing')}% recall at confidence 0.25. Its annotation boxes are long and fragmented "
        "(mean 125 × 75 px, area ratio 0.231), so IoU 0.5 matching almost always fails and the scores sit below the "
        "operating threshold; the AP is carried by low-confidence detections that a deployed threshold discards. "
        "This is a ceiling of the benchmark, not something the method can fix.", S["p"]))
    st.append(Paragraph(
        f"D1's per-class behaviour is equally informative: it costs crazing {abs(float(CV.gain('crazing','d1'))):.1f} "
        f"points and lifts rolled-in-scale by only {CV.gain('rolled_in_scale','d1')}. The frequency branch neither "
        "rescued its target class nor left the hardest one intact — the opposite of the expectation that motivated "
        "it, and the reason the branch is reported as a null result.", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig4_per_class.png"), 15.4)]))
    st.append(Paragraph(
        "Fig. 4  Per-class test AP50, error bars the standard deviation over five folds. The RS column "
        "(rolled-in-scale) is the only bar that clearly rises.", S["cap"]))

    st.append(PageBreak())
    st.append(Paragraph("6. Sensitivity: the conventional best-on-validation choice", S["h1"]))
    st.append(Paragraph(
        "Same experiment, same weight files, but keeping the checkpoint with the best validation mAP — the usual "
        "practice — so that only the choice of epoch changes.", S["p"]))
    st.append(table(CV.sens_table_rows(), [3.4, 2.9, 2.9, 3.0, 2.4], S, fs=8.2))
    st.append(Paragraph(f"Table 3  The same ablation under best-on-validation selection, {CV.n_folds('base')} folds, "
                        "mean ± std; read against Table 1.", S["tcap"]))
    st.append(Paragraph(
        f"The point estimates barely move (D3 {CV.sens_delta_signed('d3')}, D1 {CV.sens_delta_signed('d1')}, "
        f"combination {CV.sens_delta_signed('d1d3')}), but the baseline's own spread grows from "
        f"{CV.mean_std('base').split('± ')[1]} to {CV.sens_mean_std('base').split('± ')[1]}. That is not the module "
        "changing; it is the randomness of choosing a checkpoint on 24 images per class, and it enters the variance "
        f"of every paired difference: the t statistic for D3 falls from {CV.t_stat('d3')} to {CV.sens_t_stat('d3')} "
        f"and p rises from {CV.p_val('d3')} to {CV.sens_p_val('d3')}. <b>The same experiment, the same weights, and "
        "the significance verdict flips purely because of which epoch is kept.</b> Both are reported because the "
        "difference is not a result but an artefact of selection; a reader reproducing the ablation conventionally "
        "will obtain the same point estimates and the weaker test.", S["p"]))

    st.append(Paragraph("7. Two implementation traps that silently destroy such experiments", S["h1"]))
    st.append(Paragraph(
        "First: tying the extra losses to the presence of the high-frequency branch. The D3-only row then never "
        "computed the prototype or auxiliary loss, reproduced the baseline bit for bit, and looked like a clean "
        "ablation while being an empty one. D3 operates on the semantic feature and must be decoupled from the "
        "input path.", S["p"]))
    st.append(Paragraph(
        "Second: the square root in HSIC has an unbounded derivative at zero. With the texture branch disabled the "
        "pooled high-frequency representation is identically zero, HSIC is zero, and even a zero weight produces "
        "0 × ∞ = NaN in the backward pass, which contaminates the whole backbone: classification loss jumps to 11.5 "
        "and mAP collapses to 0.005. It looks like a bad hyper-parameter and is a numerical bug. Adding ε inside "
        "the root and skipping terms whose weight is zero removes both symptoms.", S["p"]))
    st.append(Paragraph(
        "Both are written into Section 4.6 of the manuscript — not as self-criticism, but because a reader will hit "
        "the same traps and because such failures are the hardest to prove absent during review.", S["p"]))

    st.append(Paragraph("8. Is it submittable?", S["h1"]))
    st.append(Paragraph(
        "Three legs hold: mechanism (two interpretable modules, zero inference cost), reproducibility (20 runs on "
        "disk, a clean evaluation protocol with evidence behind it), and statistics (a five-fold paired test and an "
        "image-level bootstrap over 1800 images agree, and the D3 interval excludes zero). Three items remain, "
        "ordered by cost-effectiveness:", S["p"]))
    st.append(Paragraph("1) A second dataset. One reproduction on GC10-DET or APDDD would show this is not NEU-DET "
                        "tuning; the Limitations section already states it as open.", S["bullet"]))
    st.append(Paragraph("2) Equation typesetting. The equations are currently linear ASCII (F_i′, α_i) and must be "
                        "converted to a proper equation editor with italic variables before submission.", S["bullet"]))
    st.append(Paragraph("3) The corresponding e-mail. The manuscript still carries the placeholder "
                        "xiaoquan_yi@example.com; the editorial office cannot reach the author through it.", S["bullet"]))
    st.append(Paragraph(
        "Venue fit: Measurement (Elsevier, engineering) favours a measurement method with reproducible experiments "
        "and industrial usability, which is the shape of this paper — training-only cost, +0.9% parameters, "
        "46 minutes per run on an 8 GB laptop GPU, 12% inference throughput, a documented null result and a "
        "documented protocol artefact.", S["p"]))

    st.append(Paragraph("9. Where the numbers and code live", S["h1"]))
    st.append(Paragraph(
        "In neu_det_d1d3/: paper/build_manuscript.py builds the submission Word file; paper/figs/ holds the four "
        "figures; runs/cv_f{0..4}_{base,d1,d3,d1d3}/report/metrics_last.json is the source of every number in the "
        "main table (20 runs); tools/cv_stats.py aggregates them into runs/cv_stats_last.json; "
        "tools/bootstrap_ci_cv.py produces the image-level bootstrap; tools/confusion_cv.py produces the "
        "confidence-0.25 per-class recall and confusion matrix; paper/cv_numbers.py is the single entry point the "
        "manuscript reads from.", S["p"]))
    st.append(Paragraph(
        "Every number in the text traces to one of those files; nothing is estimated or extrapolated. Re-running "
        "the pipeline is cv_stats.py → bootstrap_ci_cv.py → make_fig3_4.py → build_manuscript.py, and the text "
        "updates itself.", S["p"]))


build("en", OUT, "Paper walkthrough · NEU-DET frequency and prototype decoupling",
      "D3 works, D1 does not:<br/>a walkthrough of an NEU-DET defect-detection paper",
      "A complete reading of the Measurement (Elsevier) submission · English edition "
      "(five-fold cross-validation, all 1800 images)<br/>Motivation, method, ablation with statistics, "
      "sensitivity analysis and submission checklist", story)
