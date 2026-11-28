# Optional cheatsheet tests (docs/spec_freeze_20261126.md, amendment A9; docs/stats_cheatsheet.html). Exploratory, unadjusted, two-sided, alpha 0.05.
# Usage: Rscript scripts/47_cheatsheet_optional_tests.R <extract_dir> <out_tables_dir>
# Input: doctors_all.csv from scripts/41 (anonymous ids, no NPI). Output: one aggregate CSV.
# Step 0 reruns the stored Welch tests (results_03_welch_20261127.csv) and stops unless they are reproduced.
args <- commandArgs(TRUE); ex <- args[1]; ot <- args[2]; TAG <- "20261128"
out_csv <- file.path(ot, paste0("results_09_cheatsheet_optional_", TAG, ".csv"))
if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
strength <- function(p) if (is.na(p)) NA else if (p < 0.01) "strong" else if (p < 0.05) "moderate" else if (p < 0.10) "weak" else "little or no"
groups3 <- function(cl, gp) {   # identical grouping to scripts/43 section 4
  x <- DA[DA$drug_class == cl & DA$group == gp, ]; pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], 0.75)
  x$grp <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid")); x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA)
  x <- x[!is.na(x$sh), c("grp", "sh")]; x$grp <- factor(x$grp, levels = c("none", "mid", "top")); x
}
W0 <- read.csv(file.path(ot, "results_03_welch_20261127.csv"), stringsAsFactors = FALSE)
res <- list(); add <- function(...) res[[length(res) + 1]] <<- data.frame(..., stringsAsFactors = FALSE)
for (w in list(c("rituximab", "oncology"), c("bevacizumab", "ophthalmology"))) {
  x <- groups3(w[1], w[2]); a <- x$sh[x$grp == "top"]; b <- x$sh[x$grp == "none"]; s <- W0[W0$class == w[1] & W0$group == w[2], ]
  tt <- t.test(a, b); ok <- length(a) == s$n_top_obs && length(b) == s$n_none_obs && isTRUE(all.equal(tt$p.value, s$p_two_sided, tolerance = 1e-8))
  cat(sprintf("reproduce Welch %s %s: n %d/%d p %.6f (stored %.6f) -> %s\n", w[1], w[2], length(a), length(b), tt$p.value, s$p_two_sided, ok)); if (!ok) stop("not reproduced; nothing new run")
  n <- table(x$grp); means <- tapply(x$sh, x$grp, mean); ns <- sprintf("none %d, mid %d, top %d", n[["none"]], n[["mid"]], n[["top"]])
  mn <- sprintf("mean share none %.3f, mid %.3f, top %.3f", means[["none"]], means[["mid"]], means[["top"]])
  ow <- tryCatch(oneway.test(sh ~ grp, data = x, var.equal = FALSE), error = function(e) e)
  if (inherits(ow, "error")) add(check = "A9-i", test = "Welch one-way ANOVA", class = w[1], group = w[2], n = nrow(x), statistic = NA, df1 = NA, df2 = NA, p = NA, strength = NA, note = paste(ns, "|", mn, "| not computable:", conditionMessage(ow)))
  else add(check = "A9-i", test = "Welch one-way ANOVA", class = w[1], group = w[2], n = nrow(x), statistic = unname(ow$statistic), df1 = unname(ow$parameter[1]), df2 = unname(ow$parameter[2]), p = ow$p.value, strength = strength(ow$p.value), note = paste(ns, "|", mn))
  kw <- kruskal.test(sh ~ grp, data = x)
  add(check = "A9-ii", test = "Kruskal-Wallis", class = w[1], group = w[2], n = nrow(x), statistic = unname(kw$statistic), df1 = unname(kw$parameter), df2 = NA, p = kw$p.value, strength = strength(kw$p.value), note = ns)
  if (kw$p.value < 0.05) {
    pw <- suppressWarnings(pairwise.wilcox.test(x$sh, x$grp, p.adjust.method = "holm", exact = FALSE))$p.value
    for (r in rownames(pw)) for (cc in colnames(pw)) if (!is.na(pw[r, cc]))
      add(check = "A9-ii post hoc", test = "pairwise Wilcoxon, Holm", class = w[1], group = w[2], n = NA, statistic = NA, df1 = NA, df2 = NA, p = pw[r, cc], strength = strength(pw[r, cc]), note = paste(r, "vs", cc, "(Holm-adjusted p)"))
  }
  set.seed(1); y2 <- c(a, b); g2 <- rep(c("top", "none"), c(length(a), length(b))); obs <- mean(a) - mean(b)
  perm <- replicate(10000, { g <- sample(g2); mean(y2[g == "top"]) - mean(y2[g == "none"]) })
  pp <- (sum(abs(perm) >= abs(obs)) + 1) / (10000 + 1)
  add(check = "A9-iii", test = "Permutation test (10,000 shuffles)", class = w[1], group = w[2], n = length(y2), statistic = obs, df1 = NA, df2 = NA, p = pp, strength = strength(pp), note = sprintf("statistic = mean share top minus none; top %d, none %d", length(a), length(b)))
}
out <- do.call(rbind, res); write.csv(out, out_csv, row.names = FALSE); print(out, row.names = FALSE); cat("wrote", out_csv, "\n")
