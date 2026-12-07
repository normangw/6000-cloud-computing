# Bevacizumab oncology payment-group tests, as run for rituximab oncology (docs/spec_freeze_20261126.md, amendment A12, 2026-12-03).
# Owner-requested exception to the 100-per-group rule (top group 52). Exploratory, unadjusted, two-sided, alpha 0.05.
# Usage: Rscript scripts/55_bev_oncology_group_tests.R <extract_dir> <out_tables_dir>
# Input: doctors_all.csv from scripts/41 (anonymous ids, no NPI). Output: one aggregate CSV (no doctor-level rows).
args <- commandArgs(TRUE); ex <- args[1]; ot <- args[2]; TAG <- "20261203"
out_csv <- file.path(ot, paste0("results_13_bev_oncology_group_tests_", TAG, ".csv"))
if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
strength <- function(p) if (is.na(p)) NA else if (p < 0.01) "strong" else if (p < 0.05) "moderate" else if (p < 0.10) "weak" else "little or no"
cl <- "bevacizumab"; gp <- "oncology"
x <- DA[DA$drug_class == cl & DA$group == gp, ]; pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], 0.75)
x$grp <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid"))   # identical grouping to scripts/43 section 4 and scripts/47
# Step 0: at-risk counts and cutoff must match the stored Welch table (results_03_welch_20261127.csv)
W0 <- read.csv(file.path(ot, "results_03_welch_20261127.csv"), stringsAsFactors = FALSE); s <- W0[W0$class == cl & W0$group == gp, ]
ok <- nrow(x) == s$n_doctors && sum(x$grp == "top") == s$n_top && sum(x$grp == "none") == s$n_none && abs(unname(q3) - s$q3_cutoff_usd) < 0.01
cat(sprintf("step 0: doctors %d (stored %d), top %d (%d), none %d (%d), q3 %.2f (%.2f) -> %s\n", nrow(x), s$n_doctors, sum(x$grp == "top"), s$n_top,
            sum(x$grp == "none"), s$n_none, q3, s$q3_cutoff_usd, ok)); if (!ok) stop("extract does not match the stored counts; nothing run")
x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA); x <- x[!is.na(x$sh), c("grp", "sh")]; x$grp <- factor(x$grp, levels = c("none", "mid", "top"))
n <- table(x$grp); means <- tapply(x$sh, x$grp, mean); meds <- tapply(x$sh, x$grp, median)
ns <- sprintf("none %d, mid %d, top %d (doctors with a visible post-launch row)", n[["none"]], n[["mid"]], n[["top"]])
mn <- sprintf("mean share none %.3f, mid %.3f, top %.3f; median %.3f, %.3f, %.3f", means[["none"]], means[["mid"]], means[["top"]], meds[["none"]], meds[["mid"]], meds[["top"]])
res <- list(); add <- function(...) res[[length(res) + 1]] <<- data.frame(..., stringsAsFactors = FALSE)
a <- x$sh[x$grp == "top"]; b <- x$sh[x$grp == "none"]
tt <- t.test(a, b)
add(check = "A12-i", test = "Welch t-test, top vs none", n = length(a) + length(b), statistic = unname(tt$statistic), df1 = unname(tt$parameter), df2 = NA,
    estimate = mean(a) - mean(b), ci95_lo = tt$conf.int[1], ci95_hi = tt$conf.int[2], p = tt$p.value, strength = strength(tt$p.value),
    note = sprintf("difference = mean share top minus none; top %d, none %d", length(a), length(b)))
ow <- tryCatch(oneway.test(sh ~ grp, data = x, var.equal = FALSE), error = function(e) e)
if (inherits(ow, "error")) add(check = "A12-ii", test = "Welch one-way ANOVA", n = nrow(x), statistic = NA, df1 = NA, df2 = NA, estimate = NA, ci95_lo = NA, ci95_hi = NA,
                               p = NA, strength = NA, note = paste(ns, "|", mn, "| not computable:", conditionMessage(ow))) else
  add(check = "A12-ii", test = "Welch one-way ANOVA", n = nrow(x), statistic = unname(ow$statistic), df1 = unname(ow$parameter[1]), df2 = unname(ow$parameter[2]),
      estimate = NA, ci95_lo = NA, ci95_hi = NA, p = ow$p.value, strength = strength(ow$p.value), note = paste(ns, "|", mn))
kw <- kruskal.test(sh ~ grp, data = x)
add(check = "A12-iii", test = "Kruskal-Wallis", n = nrow(x), statistic = unname(kw$statistic), df1 = unname(kw$parameter), df2 = NA, estimate = NA, ci95_lo = NA, ci95_hi = NA,
    p = kw$p.value, strength = strength(kw$p.value), note = ns)
if (kw$p.value < 0.05) {
  pw <- suppressWarnings(pairwise.wilcox.test(x$sh, x$grp, p.adjust.method = "holm", exact = FALSE))$p.value
  for (r in rownames(pw)) for (cc in colnames(pw)) if (!is.na(pw[r, cc]))
    add(check = "A12-iii post hoc", test = "pairwise Wilcoxon, Holm", n = NA, statistic = NA, df1 = NA, df2 = NA, estimate = NA, ci95_lo = NA, ci95_hi = NA,
        p = pw[r, cc], strength = strength(pw[r, cc]), note = paste(r, "vs", cc, "(Holm-adjusted p)"))
}
set.seed(1); y2 <- c(a, b); g2 <- rep(c("top", "none"), c(length(a), length(b))); obs <- mean(a) - mean(b)
perm <- replicate(10000, { g <- sample(g2); mean(y2[g == "top"]) - mean(y2[g == "none"]) })
pp <- (sum(abs(perm) >= abs(obs)) + 1) / (10000 + 1)
add(check = "A12-iv", test = "Permutation test (10,000 shuffles)", n = length(y2), statistic = obs, df1 = NA, df2 = NA, estimate = obs, ci95_lo = NA, ci95_hi = NA,
    p = pp, strength = strength(pp), note = sprintf("statistic = mean share top minus none; top %d, none %d", length(a), length(b)))
out <- do.call(rbind, res); out <- cbind(class = cl, group = gp, out)
write.csv(out, out_csv, row.names = FALSE); print(out[, c("check", "test", "n", "statistic", "df1", "df2", "estimate", "ci95_lo", "ci95_hi", "p", "strength")], row.names = FALSE)
cat(ns, "\n", mn, "\n", "wrote", out_csv, "\n")
