# Assumption audit (docs/spec_freeze_20261126.md, amendment A7). ONE run; frozen models re-fitted unchanged; rules fixed in A7 before this run.
# Usage: Rscript scripts/45_assumption_audit.R <extract_dir> <out_dir>. Aggregates only.
suppressMessages({library(sandwich); library(lmtest)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; TAG <- "20261127"
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE); DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975); specs_run <- 0
src <- readLines("scripts/43_estimate_frozen_specs.R"); a <- grep("^## ---------- helpers", src); b <- grep("^## ---------- 1. SAMPLE CHECK", src); eval(parse(text = src[a:(b - 1)]))
dcl <- function(cl, st) D[D$drug_class == cl & D$stratum == st, ]
CL <- list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"))
F_MAIN <- "ev ~ E + yr + sp + factor(dec) + lother + lbios"
R <- list(); add <- function(analysis, unit, id, check, rule, result, ok) R[[length(R) + 1]] <<- data.frame(analysis = analysis, unit = unit, check_id = id, check = check, rule = rule, result = result, status = ifelse(is.na(ok), "FAIL", ifelse(ok, "PASS", "FAIL")), stringsAsFactors = FALSE)
gvif <- function(X, groups) { Rm <- cor(X); sapply(unique(groups), function(g) { i <- which(groups == g); j <- which(groups != g); gv <- if (length(j) == 0) 1 else det(Rm[i, i, drop = FALSE]) * det(Rm[j, j, drop = FALSE]) / det(Rm); gv^(1 / length(i)) }) }  # = (GVIF^(1/(2df)))^2
cl_wald <- function(fit, cl, idx) { b <- coef(fit)[idx]; ok <- !is.na(b); b <- b[ok]; V <- vc_cl(fit, cl)[names(b), names(b), drop = FALSE]; W <- tryCatch(as.numeric(t(b) %*% solve(V) %*% b), error = function(e) NA); c(W = W, df = length(b), p = if (is.na(W) || W < 0) NA else pchisq(W, length(b), lower.tail = FALSE)) }
f3 <- function(x) sprintf("%.3f", x)
## ---------------- HAZARD ----------------
for (a_ in CL) {
  cl <- a_[1]; st <- a_[2]; U <- cl; dcp <- prep_dc(dcl(cl, st)); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ]); dd <- dcp[dcp$id %in% m$id, ]
  fit <- glm(as.formula(F_MAIN), data = m, family = binomial()); vc <- vc_cl(fit, m$id); k <- length(coef(fit)); eb <- coef(fit)["E"]; es <- sqrt(vc["E", "E"]); lo <- eb - Z975 * es; hi <- eb + Z975 * es
  excl <- function(l, h) l > 0 | h < 0
  add("Hazard", U, "H1", "Events per parameter", ">= 10", sprintf("%d events / %d parameters = %.1f", sum(m$ev), k, sum(m$ev) / k), sum(m$ev) / k >= 10)
  frm <- as.formula(sub("ev", "", F_MAIN)); X <- model.matrix(frm, m); tl <- attr(terms(frm), "term.labels"); grp <- tl[attr(X, "assign")[-1]]; gv <- gvif(X[, -1, drop = FALSE], grp)
  add("Hazard", U, "H2", "Collinearity (largest VIF)", "<= 5 for every covariate group", sprintf("largest %.2f (%s)", max(gv), names(gv)[which.max(gv)]), all(gv <= 5))
  zc <- do.call(rbind, lapply(c("sp", "dec"), function(f) { tb <- table(m[[f]], m$ev); data.frame(f = f, cat = rownames(tb), z = tb[, "1"] == 0 | tb[, "0"] == 0) })); ty <- table(m$yr, m$ev); yz <- rownames(ty)[ty[, "1"] == 0 | ty[, "0"] == 0]
  add("Hazard", U, "H3", "Separation (zero events or zero non-events)", "none outside year indicators; converged", sprintf("non-year categories with a zero cell: %d; converged: %s; year categories with a zero cell (exempt, reported): %s", sum(zc$z), fit$converged, if (length(yz)) paste0(yz, " (", ty[yz, "1"], " events, ", ty[yz, "0"], " non-events)", collapse = "; ") else "none"), sum(zc$z) == 0 && fit$converged)
  m$E2 <- m$E^2; fq2 <- glm(ev ~ E + E2 + yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); wq <- cl_wald(fq2, m$id, "E2")
  pay <- dd$pay_orig_2019; qs <- quantile(pay[pay > 0], c(.25, .5, .75)); m$grp <- factor(ifelse(m$pay_orig_2019 == 0, "none", ifelse(m$pay_orig_2019 <= qs[1], "Q1", ifelse(m$pay_orig_2019 <= qs[2], "Q2", ifelse(m$pay_orig_2019 <= qs[3], "Q3", "Q4")))), levels = c("none", "Q1", "Q2", "Q3", "Q4"))
  fq <- glm(ev ~ grp + yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); qb <- coef(fq)[grep("^grp", names(coef(fq)))]; same <- all(qb < 0) || all(qb > 0)
  add("Hazard", U, "H4", "Linearity in ln(1 + dollars)", "quadratic p >= 0.05 and quartile ORs all on one side of 1", sprintf("quadratic p = %s; quartile ORs Q1-Q4 = %s", f3(wq["p"]), paste(f3(exp(qb)), collapse = ", ")), !is.na(wq["p"]) && wq["p"] >= 0.05 && same)
  fi <- glm(ev ~ E * yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); wi <- cl_wald(fi, m$id, grep("^E:yr", names(coef(fi)), value = TRUE))
  add("Hazard", U, "H5", "Functional form of time (exposure x year, joint)", "joint p >= 0.05 (not computable = FAIL)", sprintf("joint Wald chi-square = %s on %d df, p = %s", f3(wi["W"]), wi["df"], f3(wi["p"])), !is.na(wi["p"]) && wi["p"] >= 0.05)
  fc <- tryCatch(glm(as.formula(F_MAIN), data = m, family = binomial("cloglog")), error = function(e) NULL)
  if (is.null(fc)) add("Hazard", U, "H6", "Link (logit vs cloglog)", "same sign and same interval-excludes-zero status", "cloglog did not fit", NA) else { vcc <- vc_cl(fc, m$id); cb <- coef(fc)["E"]; cs <- sqrt(vcc["E", "E"]); cl_ <- cb - Z975 * cs; ch <- cb + Z975 * cs
    add("Hazard", U, "H6", "Link (logit vs cloglog)", "same sign and same interval-excludes-zero status", sprintf("logit %s [%s, %s]; cloglog %s [%s, %s]", f3(eb), f3(lo), f3(hi), f3(cb), f3(cl_), f3(ch)), sign(eb) == sign(cb) && excl(lo, hi) == excl(cl_, ch)) }
  cut1 <- quantile(dd$Eb, 0.99); mi <- m[!m$id %in% dd$id[dd$Eb > cut1], ]; fi1 <- glm(as.formula(F_MAIN), data = mi, family = binomial()); vi <- vc_cl(fi1, mi$id); ib <- coef(fi1)["E"]; is_ <- sqrt(vi["E", "E"]); il <- ib - Z975 * is_; ih <- ib + Z975 * is_
  add("Hazard", U, "H7", "Influence (leave out top 1% of exposure)", "same sign and same interval-excludes-zero status", sprintf("all %s [%s, %s]; without top 1%% %s [%s, %s]", f3(eb), f3(lo), f3(hi), f3(ib), f3(il), f3(ih)), sign(eb) == sign(ib) && excl(lo, hi) == excl(il, ih))
  p <- fitted(fit); br <- unique(quantile(p, seq(0, 1, .1))); bin <- cut(p, br, include.lowest = TRUE); cal <- do.call(rbind, lapply(levels(bin), function(l) { i <- bin == l; data.frame(n = sum(i), obs = mean(m$ev[i]), pred = mean(p[i])) })); ev_ <- cal[cal$n >= 30, ]; mx <- if (nrow(ev_)) max(abs(ev_$obs - ev_$pred)) else NA
  add("Hazard", U, "H8", "Calibration (observed vs predicted by risk decile)", "within 10 points in every decile with >= 30 person-years", sprintf("%d risk bins, %d with >= 30 person-years; largest gap %.1f points", nrow(cal), nrow(ev_), 100 * mx), !is.na(mx) && mx <= 0.10)
}
## ---------------- GRADIENT ----------------
for (a_ in CL) {
  cl <- a_[1]; st <- a_[2]; U <- cl; dcx <- prep_dc(dcl(cl, st)); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year >= 2020, ]
  m <- merge(yy[, c("id", "year", "biosimilar_share", "units_total")], dcx, by = "id"); m$yr <- factor(m$year); m$spyr <- interaction(m$sp, m$yr); wvec_all <- m$base_units / mean(m$base_units)
  rhs <- "E + yr + spyr + factor(dec) + lother + lbios"; res <- list()
  for (wt in c("weighted", "unweighted")) for (f in c("ols", "frac")) {
    wvec <- if (wt == "weighted") wvec_all else NULL
    fit <- if (f == "ols") lm(as.formula(paste("biosimilar_share ~", rhs)), data = m, weights = wvec) else suppressWarnings(glm(as.formula(paste("biosimilar_share ~", rhs)), data = m, family = quasibinomial(), weights = wvec, control = glm.control(maxit = 100)))
    V <- vc_cl(fit, m$id); b <- coef(fit)["E"]; s <- sqrt(V["E", "E"]); fv <- fitted(fit)
    res[[paste(wt, f)]] <- list(b = b, lo = b - Z95 * s, hi = b + Z95 * s, out = mean(fv < 0 | fv > 1), near = mean(fv < 0.001 | fv > 0.999))
  }
  ow <- res[["weighted ols"]]; ou <- res[["unweighted ols"]]; fw <- res[["weighted frac"]]; fu <- res[["unweighted frac"]]
  add("Gradient", U, "G1", "Bounds", "OLS: < 5% of fitted outside 0-1; frac. logit: <= 5% of rows within 0.001 of 0 or 1; both weightings", sprintf("OLS outside [0,1]: %.1f%% weighted, %.1f%% unweighted; fractional logit within 0.001 of a bound: %.1f%% weighted, %.1f%% unweighted", 100 * ow$out, 100 * ou$out, 100 * fw$near, 100 * fu$near), ow$out < .05 && ou$out < .05 && fw$near <= .05 && fu$near <= .05)
  ex <- function(r) r$lo > 0 | r$hi < 0
  add("Gradient", U, "G2", "Agreement of OLS and fractional logit", "same sign and same interval-excludes-zero status, both weightings", sprintf("weighted: OLS %s [%s, %s], frac %s [%s, %s]; unweighted: OLS %s [%s, %s], frac %s [%s, %s]", f3(ow$b), f3(ow$lo), f3(ow$hi), f3(fw$b), f3(fw$lo), f3(fw$hi), f3(ou$b), f3(ou$lo), f3(ou$hi), f3(fu$b), f3(fu$lo), f3(fu$hi)),
      sign(ow$b) == sign(fw$b) && ex(ow) == ex(fw) && sign(ou$b) == sign(fu$b) && ex(ou) == ex(fu))
}
## ---------------- WELCH (tested strata only) ----------------
for (cl in c("bevacizumab", "rituximab")) for (gp in c("oncology", "rheumatology", "ophthalmology", "other")) {
  x <- DA[DA$drug_class == cl & DA$group == gp, ]; if (!nrow(x)) next; pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], .75); g <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid")); if (sum(g == "top") < 100 || sum(g == "none") < 100) next
  x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA); a1 <- x$sh[g == "top" & !is.na(x$sh)]; b1 <- x$sh[g == "none" & !is.na(x$sh)]
  tw <- t.test(a1, b1); wc <- suppressWarnings(wilcox.test(a1, b1, conf.int = TRUE, exact = FALSE)); dirw <- sign(mean(rank(c(a1, b1))[seq_along(a1)]) - mean(rank(c(a1, b1))[-seq_along(a1)]))
  add("Welch", paste(cl, gp), "W1", "Doctor level and agreement with Wilcoxon rank-sum", "one row per doctor; same direction and same decision at 0.05", sprintf("Welch diff %s, p = %s; Wilcoxon rank direction %s, p = %s; doctors %d vs %d", f3(unname(tw$estimate[1] - tw$estimate[2])), f3(tw$p.value), ifelse(dirw < 0, "top lower", ifelse(dirw > 0, "top higher", "equal")), f3(wc$p.value), length(a1), length(b1)),
      sign(tw$estimate[1] - tw$estimate[2]) == dirw && (tw$p.value < .05) == (wc$p.value < .05))
}
## ---------------- CHI-SQUARE ----------------
for (a_ in list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"), c("rituximab", "rheumatology"))) {
  cl <- a_[1]; st <- a_[2]; dcx <- dcl(cl, st); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year %in% 2020:2022, ]; pay <- dcx$pay_orig_2019; qs <- quantile(pay[pay > 0], c(.25, .5, .75))
  dcx$grp <- ifelse(pay == 0, "0", ifelse(pay <= qs[1], "1", ifelse(pay <= qs[2], "2", ifelse(pay <= qs[3], "3", "4")))); obs <- unique(yy$id); adopt <- unique(yy$id[yy$biosimilar_share >= .5])
  dcx$status <- ifelse(dcx$id %in% adopt, "adopter", ifelse(dcx$id %in% obs, "non-adopter", "not observed")); o <- table(dcx$grp[dcx$status != "not observed"], dcx$status[dcx$status != "not observed"]); ct <- suppressWarnings(chisq.test(o)); me <- min(ct$expected)
  add("Chi-square", paste(cl, sub(" .*", "", st)), "X1", "Expected cell counts", "every expected count >= 5", sprintf("smallest expected count %.2f; cells below 5: %d of %d", me, sum(ct$expected < 5), length(ct$expected)), me >= 5)
}
A <- do.call(rbind, R); write.csv(A, file.path(od, paste0("results_07_assumption_audit_checks_", TAG, ".csv")), row.names = FALSE)
ov <- aggregate(status ~ analysis + unit, A, function(s) if (all(s == "PASS")) "PASSES all checks" else paste("FAILS", sum(s == "FAIL"))); ov$failed_checks <- sapply(seq_len(nrow(ov)), function(i) paste(A$check_id[A$analysis == ov$analysis[i] & A$unit == ov$unit[i] & A$status == "FAIL"], collapse = ", "))
write.csv(ov, file.path(od, paste0("results_07_assumption_audit_overall_", TAG, ".csv")), row.names = FALSE)
options(width = 250); print(A[, c("analysis", "unit", "check_id", "result", "status")], row.names = FALSE); print(ov, row.names = FALSE)
