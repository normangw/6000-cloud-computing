# Cheatsheet checks (docs/spec_freeze_20261126.md, amendment A8; docs/stats_cheatsheet.html). Exploratory, unadjusted, two-sided, alpha 0.05.
# Usage: Rscript scripts/46_cheatsheet_checks.R <extract_dir> <out_tables_dir> <out_figures_dir>
# Inputs: anonymous-id extracts from scripts/40 and 41 (no NPI). Outputs: aggregate CSV and Q-Q plot PNGs only.
# Step 0 reruns the original Welch and chi-square tests exactly as scripts/43_estimate_frozen_specs.R does and stops unless they
# reproduce results_03_welch_20261127.csv and results_04_chisq_20261127.csv.
args <- commandArgs(TRUE); ex <- args[1]; ot <- args[2]; of <- args[3]
TAG <- "20261128"
out_csv <- file.path(ot, paste0("results_08_cheatsheet_checks_", TAG, ".csv"))
if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
dcl <- function(cl, st) D[D$drug_class == cl & D$stratum == st, ]
strength <- function(p) if (is.na(p)) NA else if (p < 0.01) "strong" else if (p < 0.05) "moderate" else if (p < 0.10) "weak" else "little or no"
res <- list(); add <- function(...) res[[length(res) + 1]] <<- data.frame(..., stringsAsFactors = FALSE)
close_enough <- function(a, b) isTRUE(all.equal(as.numeric(a), as.numeric(b), tolerance = 1e-8))

## ---------- Welch groups (identical to scripts/43 section 4) ----------
welch_groups <- function(cl, gp) {
  x <- DA[DA$drug_class == cl & DA$group == gp, ]; pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], 0.75)
  x$grp <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid")); x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA)
  list(a = x$sh[x$grp == "top" & !is.na(x$sh)], b = x$sh[x$grp == "none" & !is.na(x$sh)])
}
## ---------- chi-square tables (identical to scripts/43 section 5) ----------
chisq_table <- function(cl, st) {
  dcx <- dcl(cl, st); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year %in% 2020:2022, ]
  pay <- dcx$pay_orig_2019; qs <- quantile(pay[pay > 0], c(0.25, 0.5, 0.75))
  dcx$grp <- ifelse(pay == 0, "0 none", ifelse(pay <= qs[1], "1 Q1", ifelse(pay <= qs[2], "2 Q2", ifelse(pay <= qs[3], "3 Q3", "4 Q4 (top)"))))
  obs <- unique(yy$id); adopt <- unique(yy$id[yy$biosimilar_share >= 0.5])
  dcx$status <- ifelse(dcx$id %in% adopt, "adopter", ifelse(dcx$id %in% obs, "non-adopter", "not observed"))
  table(group = dcx$grp, status = dcx$status)[, c("adopter", "non-adopter"), drop = FALSE]
}

## ---------- Step 0: reproduce the stored results ----------
W0 <- read.csv(file.path(ot, "results_03_welch_20261127.csv"), stringsAsFactors = FALSE); C0 <- read.csv(file.path(ot, "results_04_chisq_20261127.csv"), stringsAsFactors = FALSE)
WELCH <- list(c("rituximab", "oncology"), c("bevacizumab", "ophthalmology"))
for (w in WELCH) {
  g <- welch_groups(w[1], w[2]); tt <- t.test(g$a, g$b, var.equal = FALSE); s <- W0[W0$class == w[1] & W0$group == w[2], ]
  ok <- length(g$a) == s$n_top_obs && length(g$b) == s$n_none_obs && close_enough(tt$p.value, s$p_two_sided) && close_enough(tt$estimate[1] - tt$estimate[2], s$diff)
  cat(sprintf("reproduce Welch %s %s: n %d/%d, p %.6f (stored %.6f) -> %s\n", w[1], w[2], length(g$a), length(g$b), tt$p.value, s$p_two_sided, ok))
  if (!ok) stop("Welch result not reproduced; nothing new run")
}
CHI <- list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"), c("rituximab", "rheumatology"))
for (a in CHI) {
  o <- chisq_table(a[1], a[2]); ct <- suppressWarnings(chisq.test(o)); s <- C0[C0$class == a[1] & C0$stratum == a[2], ]
  ok <- sum(o) == s$n_observed && close_enough(ct$statistic, s$chisq) && close_enough(ct$p.value, s$p)
  cat(sprintf("reproduce chi-square %s %s: n %d, chisq %.4f (stored %.4f) -> %s\n", a[1], a[2], sum(o), ct$statistic, s$chisq, ok))
  if (!ok) stop("chi-square result not reproduced; nothing new run")
}

## ---------- (i) Fisher's exact, rituximab rheumatology 5 x 2 ----------
o <- chisq_table("rituximab", "rheumatology"); ft <- fisher.test(o)
add(check = "A8-i", test = "Fisher's exact (5 x 2)", class = "rituximab", group = "rheumatology", comparison = "5 payment groups x adopter / non-adopter (observed doctors)",
    n_a = sum(o), n_b = NA, estimate = NA, ci95_lo = NA, ci95_hi = NA, statistic = NA, p = ft$p.value, strength = strength(ft$p.value),
    note = sprintf("replaces chi-square (5 of 10 expected counts < 5); adopters by group: %s", paste(o[, "adopter"], collapse = "/")))

## ---------- (ii) Fisher's exact on any use, bevacizumab ophthalmology ----------
g <- welch_groups("bevacizumab", "ophthalmology"); tab <- matrix(c(sum(g$a > 0), sum(g$a == 0), sum(g$b > 0), sum(g$b == 0)), 2, byrow = TRUE, dimnames = list(c("top", "none"), c("any use", "no use")))
ft <- fisher.test(tab)
add(check = "A8-ii", test = "Fisher's exact (2 x 2)", class = "bevacizumab", group = "ophthalmology", comparison = "any biosimilar use: top quartile vs no payment",
    n_a = length(g$a), n_b = length(g$b), estimate = unname(ft$estimate), ci95_lo = ft$conf.int[1], ci95_hi = ft$conf.int[2], statistic = NA, p = ft$p.value, strength = strength(ft$p.value),
    note = sprintf("any use: top %d of %d, none %d of %d; estimate = conditional odds ratio (top vs none)", tab[1, 1], length(g$a), tab[2, 1], length(g$b)))

## ---------- (iii) normality and outliers for the two Welch comparisons ----------
sw <- function(v) { if (length(v) < 3 || length(unique(v)) < 2) return(c(W = NA, p = NA)); if (length(v) > 5000) v <- v[seq_len(5000)]; t <- shapiro.test(v); c(W = unname(t$statistic), p = t$p.value) }
dir.create(of, showWarnings = FALSE, recursive = TRUE)
for (w in WELCH) {
  g <- welch_groups(w[1], w[2]); df <- data.frame(y = c(g$a, g$b), grp = rep(c("top", "none"), c(length(g$a), length(g$b))))
  fit <- lm(y ~ grp, data = df); r <- resid(fit); z <- rstandard(fit)
  for (part in list(list("top quartile", g$a), list("no payment", g$b), list("pooled within-group residuals", r))) {
    s <- sw(part[[2]])
    add(check = "A8-iii", test = "Shapiro-Wilk", class = w[1], group = w[2], comparison = part[[1]], n_a = length(part[[2]]), n_b = NA, estimate = NA, ci95_lo = NA, ci95_hi = NA,
        statistic = s[["W"]], p = s[["p"]], strength = NA,
        note = if (is.na(s[["W"]])) "not computable: all values equal" else sprintf("share of values exactly 0: %.3f; exactly 1: %.3f", mean(part[[2]] == 0), mean(part[[2]] == 1)))
  }
  add(check = "A8-iii", test = "Outliers (standardized residuals)", class = w[1], group = w[2], comparison = "|z| > 3", n_a = nrow(df), n_b = NA, estimate = sum(abs(z) > 3, na.rm = TRUE),
      ci95_lo = NA, ci95_hi = NA, statistic = max(abs(z), na.rm = TRUE), p = NA, strength = NA, note = "estimate = number of doctors with |z| > 3; statistic = largest |z|")
  png(file.path(of, sprintf("results_08_qq_%s_%s_%s.png", w[1], w[2], TAG)), width = 1400, height = 700, res = 150); par(mfrow = c(1, 2))
  qqnorm(r, main = sprintf("%s %s: within-group residuals", w[1], w[2]), cex = 0.6); qqline(r, col = "red")
  hist(df$y, breaks = 20, main = "Biosimilar share (both groups)", xlab = "post-launch biosimilar share"); dev.off()
}
out <- do.call(rbind, res); write.csv(out, out_csv, row.names = FALSE)
print(out[, c("check", "test", "class", "group", "comparison", "n_a", "n_b", "estimate", "ci95_lo", "ci95_hi", "statistic", "p", "strength")], row.names = FALSE)
cat("wrote", out_csv, "\n")
