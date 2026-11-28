# Exploratory follow-ups, Stage 1 (docs/spec_freeze_20261126.md, amendment A10): (4) pre-launch volume trend, C sensitivity to
# unobserved confounding (Cinelli and Hazlett 2020, hand-coded), D leads and placebo timing. Post hoc, exploratory; no frozen model is changed.
# Usage: Rscript scripts/49_followups_stage1.R <extract_dir> <out_tables_dir>
# Inputs: anonymous-id extracts from scripts/40 and 41 (no NPI). Output: one aggregate CSV and a run log (no doctor-level rows).
suppressMessages({library(sandwich); library(lmtest)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; TAG <- "20261128_v2"
out_csv <- file.path(od, paste0("results_10_followups_stage1_", TAG, ".csv")); out_log <- file.path(od, paste0("results_10_followups_stage1_log_", TAG, ".txt"))
if (file.exists(out_csv) || file.exists(out_log)) stop("output exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975)
## helper functions taken verbatim from the frozen estimation script (same sample construction)
src <- readLines("scripts/43_estimate_frozen_specs.R"); i <- grep("^## ---------- helpers", src); j <- grep("^## ---------- 1. SAMPLE CHECK", src)
eval(parse(text = src[i:(j - 1)]))
LOG <- character(); say <- function(...) { s <- paste0(...); LOG <<- c(LOG, s); cat(s, "\n") }
res <- list(); add <- function(...) res[[length(res) + 1]] <<- data.frame(..., stringsAsFactors = FALSE)
H <- read.csv(file.path(od, "results_01_hazard_coefficients_20261127.csv"), stringsAsFactors = FALSE)
specs <- 0

main_data <- function(cl, st) {
  dcx <- D[D$drug_class == cl & D$stratum == st, ]; dcp <- prep_dc(dcx); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ])
  vol <- if (any(table(m$dec, m$ev) == 0)) "factor(quint)" else "factor(dec)"; list(dcp = dcp, m = m, vol = vol)
}
## ---------- gate: reproduce the frozen main models ----------
for (a in CLASSES) {
  md <- main_data(a[1], a[2]); f <- glm(as.formula(paste("ev ~", rhs_base("E", md$vol, FALSE, TRUE, 2))), data = md$m, family = binomial())
  or <- exp(coef(f)[["E"]]); s <- H$OR[H$class == a[1] & H$stratum == a[2] & H$model == "MAIN (frozen, no state)" & H$term == "E"]
  ok <- abs(or - s) < 1e-4; say(sprintf("gate %s: OR %.4f (stored %.4f), rows %d, switches %d, volume %s -> %s", a[1], or, s, nrow(md$m), sum(md$m$ev), md$vol, ok))
  if (!ok) stop("frozen main model not reproduced; nothing new run")
}

## ---------- (4) pre-launch volume trend ----------
for (a in CLASSES) {
  cl <- a[1]; md <- main_data(cl, a[2]); dcp <- md$dcp
  y <- Y[Y$id %in% dcp$id & Y$drug_class == cl & Y$year %in% 2016:2019 & Y$units_originator > 0, ]
  y <- merge(y, dcp[, c("id", "Eb")], by = "id"); y$lnU <- log(y$units_originator)
  for (k in 2:4) y[[paste0("d", k)]] <- as.numeric(y$year == 2020 - k) * y$Eb
  nyr <- table(y$id); multi <- names(nyr)[nyr >= 2]
  contrib <- sapply(2016:2018, function(yr) length(unique(y$id[y$year == yr & y$id %in% multi])))
  specs <- specs + 1
  f <- lm(lnU ~ d4 + d3 + d2 + factor(id) + factor(year), data = y); V <- vcovCL(f, cluster = y$id, type = "HC1")
  b <- coef(f)[c("d4", "d3", "d2")]; Vb <- V[names(b), names(b)]; W <- as.numeric(t(b) %*% solve(Vb) %*% b); p <- pchisq(W, 3, lower.tail = FALSE)
  dec <- if (any(contrib < 100) || any(is.na(b))) "INCONCLUSIVE" else if (p < 0.05) "FAIL" else "PASS"
  say(sprintf("(4) %s: %d doctor-years, %d doctors; contributing doctors 2016/2017/2018 = %s; joint Wald chi2(3) = %.3f, p = %.4f -> %s", cl, nrow(y), length(unique(y$id)), paste(contrib, collapse = "/"), W, p, dec))
  for (k in c(4, 3, 2)) { nm <- paste0("d", k); se <- sqrt(Vb[nm, nm])
    add(analysis = "(4) pre-launch volume trend", class = cl, term = sprintf("delta_k=-%d (year %d x E)", k, 2020 - k), est = b[[nm]], lo95 = b[[nm]] - Z95 * se, hi95 = b[[nm]] + Z95 * se,
        stat = NA, p = 2 * pnorm(-abs(b[[nm]] / se)), n_rows = nrow(y), n_doctors = length(unique(y$id)), decision = NA, note = "OLS ln(originator units), doctor and year effects, doctor-clustered HC1") }
  add(analysis = "(4) pre-launch volume trend", class = cl, term = "joint Wald test of the three leads", est = NA, lo95 = NA, hi95 = NA, stat = W, p = p, n_rows = nrow(y), n_doctors = length(unique(y$id)), decision = dec,
      note = sprintf("chi-square 3 df; contributing doctors 2016/2017/2018 = %s", paste(contrib, collapse = "/")))
}

## ---------- C. sensitivity to unobserved confounding (linear probability model) ----------
rv_q <- function(t, df) { f <- abs(t) / sqrt(df); 0.5 * (sqrt(f^4 + 4 * f^2) - f^2) }
rv_qa <- function(t, df, alpha = 0.05) { fq <- abs(t) / sqrt(df); fc <- abs(qt(alpha / 2, df - 1)) / sqrt(df - 1); fqa <- fq - fc
  # Cinelli and Hazlett (2020): 0 if fq <= fc; closed form if fc < fq < 1/fc; (fq^2 - fc^2) / (1 + fq^2) if fq >= 1/fc
  # (2026-11-28 fix: the first run used the wrong condition for the last branch; output v1 kept, not used)
  if (fqa <= 0) return(0); if (fq >= 1 / fc) return((fq^2 - fc^2) / (1 + fq^2)); 0.5 * (sqrt(fqa^4 + 4 * fqa^2) - fqa^2) }
part_r2 <- function(full, reduced) { rf <- sum(resid(full)^2); rr <- sum(resid(reduced)^2); (rr - rf) / rr }
for (a in CLASSES) {
  cl <- a[1]; md <- main_data(cl, a[2]); m <- md$m; rhs <- rhs_base("E", md$vol, FALSE, TRUE, 2)
  specs <- specs + 1
  f <- lm(as.formula(paste("ev ~", rhs)), data = m); est <- coef(f)[["E"]]; sm <- summary(f)$coefficients; se <- sm["E", "Std. Error"]; tt <- sm["E", "t value"]; df <- f$df.residual
  Vc <- vcovCL(f, cluster = m$id, type = "HC1"); sec <- sqrt(Vc["E", "E"]); lo <- est - Z95 * sec; hi <- est + Z95 * sec
  rv <- rv_q(tt, df); rva <- rv_qa(tt, df); r2yd <- tt^2 / (tt^2 + df)
  say(sprintf("C %s: LPM E = %.5f (doctor-clustered 95%% %.5f to %.5f); classical t = %.3f, df = %d; partial R2(Y~D|X) = %.4f; RV = %.4f; RV(alpha 0.05) = %.4f", cl, est, lo, hi, tt, df, r2yd, rv, rva))
  add(analysis = "C sensitivity (LPM)", class = cl, term = "E (linear probability model)", est = est, lo95 = lo, hi95 = hi, stat = tt, p = NA, n_rows = nrow(m), n_doctors = length(unique(m$id)), decision = NA,
      note = sprintf("classical t %.3f, df %d; partial R2 of E with outcome %.4f; RV %.4f; RV at alpha 0.05 %.4f", tt, df, r2yd, rv, rva))
  groups <- list(specialty = "sp", volume = sub("factor\\((.*)\\)", "\\1", md$vol))
  worst <- NULL
  for (g in names(groups)) {
    xs <- attr(terms(f), "term.labels"); drop <- xs[xs == groups[[g]] | xs == paste0("factor(", groups[[g]], ")")]; keep <- setdiff(xs, c("E", drop))
    fd_full <- lm(as.formula(paste("E ~", paste(c(keep, drop), collapse = " + "))), data = m); fd_red <- lm(as.formula(paste("E ~", paste(keep, collapse = " + "))), data = m)
    fy_red <- lm(as.formula(paste("ev ~", paste(c("E", keep), collapse = " + "))), data = m)
    r2dxj <- part_r2(fd_full, fd_red); r2yxj <- part_r2(f, fy_red)
    for (k in 1:3) {
      r2dz <- k * r2dxj / (1 - r2dxj); r2zxj <- k * r2dxj^2 / ((1 - k * r2dxj) * (1 - r2dxj))
      r2yz <- min(1, ((sqrt(k) + sqrt(r2zxj)) / sqrt(1 - r2zxj))^2 * (r2yxj / (1 - r2yxj)))
      bias <- se * sqrt(df) * sqrt(r2yz * r2dz / (1 - r2dz)); adj <- est - sign(est) * bias
      adj_se <- se * sqrt((1 - r2yz) / (1 - r2dz)) * sqrt(df / (df - 1)); q <- qt(0.975, df - 1)
      add(analysis = "C sensitivity (LPM)", class = cl, term = sprintf("benchmark %dx %s", k, g), est = adj, lo95 = adj - q * adj_se, hi95 = adj + q * adj_se, stat = NA, p = NA, n_rows = nrow(m), n_doctors = length(unique(m$id)), decision = NA,
          note = sprintf("bias-adjusted estimate; benchmark partial R2 with E %.4f, with outcome %.4f; implied confounder R2 with E %.4f, with outcome %.4f", r2dxj, r2yxj, r2dz, r2yz))
      if (k == 1 && (is.null(worst) || bias > worst$bias)) worst <- list(g = g, bias = bias, adj = adj, lo = adj - q * adj_se, hi = adj + q * adj_se)
    }
  }
  dec <- if (lo <= 0 && hi >= 0) "INCONCLUSIVE" else if (sign(worst$adj) == sign(est) && (worst$lo > 0 || worst$hi < 0)) "PASS" else "FAIL"
  say(sprintf("C %s: strongest benchmark at k=1 = %s, adjusted %.5f (%.5f to %.5f) -> %s", cl, worst$g, worst$adj, worst$lo, worst$hi, dec))
  add(analysis = "C sensitivity (LPM)", class = cl, term = "decision", est = NA, lo95 = NA, hi95 = NA, stat = NA, p = NA, n_rows = nrow(m), n_doctors = length(unique(m$id)), decision = dec,
      note = sprintf("strongest k=1 benchmark: %s; a bound under stated assumptions, not identification", worst$g))
}

## ---------- D. leads and placebo timing ----------
for (a in CLASSES) {
  cl <- a[1]; md <- main_data(cl, a[2]); m <- md$m[md$m$year %in% 2020:2022, ]; m$yr <- droplevels(m$yr)
  m$Lead <- log1p(sapply(seq_len(nrow(m)), function(r) m[r, paste0("pay_orig_", m$year[r] + 1)])); m$lpa <- log1p(m$placeboA_2019)
  rr <- cor(m$Lead, m$E)
  specs <- specs + 1
  warns <- character(); f <- withCallingHandlers(glm(as.formula(paste("ev ~ E + Lead + lpa + yr + sp +", md$vol, "+ lbios")), data = m, family = binomial()),
                                                warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") })
  V <- vcovCL(f, cluster = m$id, type = "HC1")
  for (tm in c("E", "Lead", "lpa")) { b <- coef(f)[[tm]]; s <- sqrt(V[tm, tm])
    add(analysis = "D leads and placebo", class = cl, term = c(E = "baseline 2019 exposure", Lead = "lead: originator-maker payments in t+1", lpa = "placebo A 2019 (makers with no product in any class)")[[tm]],
        est = b, lo95 = b - Z95 * s, hi95 = b + Z95 * s, stat = exp(b), p = 2 * pnorm(-abs(b / s)), n_rows = nrow(m), n_doctors = length(unique(m$id)), decision = NA,
        note = sprintf("logit coefficient; stat = odds ratio %.3f (95%% %.3f to %.3f); outcome years 2020-2022; %d switches", exp(b), exp(b - Z95 * s), exp(b + Z95 * s), sum(m$ev))) }
  bl <- coef(f)[["Lead"]]; sl <- sqrt(V["Lead", "Lead"]); dec <- if (bl - Z95 * sl > 0 || bl + Z95 * sl < 0) "FAIL" else "INCONCLUSIVE"
  say(sprintf("D %s: %d rows, %d switches; corr(Lead, E) = %.3f; Lead OR %.3f (95%% %.3f to %.3f) -> %s%s", cl, nrow(m), sum(m$ev), rr, exp(bl), exp(bl - Z95 * sl), exp(bl + Z95 * sl), dec,
              if (length(warns)) paste0(" | warnings: ", paste(unique(warns), collapse = "; ")) else ""))
  add(analysis = "D leads and placebo", class = cl, term = "decision", est = NA, lo95 = NA, hi95 = NA, stat = rr, p = NA, n_rows = nrow(m), n_doctors = length(unique(m$id)), decision = dec,
      note = sprintf("stat = correlation of lead with baseline exposure (%.3f)%s", rr, if (length(warns)) paste0("; warnings: ", paste(unique(warns), collapse = "; ")) else ""))
}
say(sprintf("specifications run in Stage 1: %d (count before: 123; after: %d)", specs, 123 + specs))
write.csv(do.call(rbind, res), out_csv, row.names = FALSE); writeLines(LOG, out_log); cat("wrote", out_csv, "\n")
