# Pre-declared diagnostics (docs/spec_freeze_20261126.md, amendment A6). Diagnostics only: no specification or result is changed.
# Usage: Rscript scripts/44_model_diagnostics.R <extract_dir> <out_dir>. Aggregates only. The model-building helpers are taken verbatim from script 43.
suppressMessages({library(sandwich); library(lmtest)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; TAG <- "20261127"
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975); specs_run <- 0
src <- readLines("scripts/43_estimate_frozen_specs.R"); a <- grep("^## ---------- helpers", src); b <- grep("^## ---------- 1. SAMPLE CHECK", src)
eval(parse(text = src[a:(b - 1)]))
dcl <- function(cl, st) D[D$drug_class == cl & D$stratum == st, ]
CL <- list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"))
F_MAIN <- "ev ~ E + yr + sp + factor(dec) + lother + lbios"
gvif <- function(X, groups) {            # X: design matrix without intercept; groups: term label per column
  R <- cor(X); out <- list()
  for (g in unique(groups)) { i <- which(groups == g); j <- which(groups != g)
    gv <- if (length(j) == 0) 1 else det(R[i, i, drop = FALSE]) * det(R[j, j, drop = FALSE]) / det(R)
    adj <- gv^(1 / (2 * length(i))); out[[g]] <- data.frame(term = g, df = length(i), GVIF = gv, adj = adj, VIF_equiv = adj^2, flag_above_5 = adj^2 > 5) }
  do.call(rbind, out)
}
vif_rows <- list(); cor_rows <- list(); cat_rows <- list(); infl_rows <- list(); lin_rows <- list(); ep_rows <- list()
for (a_ in CL) {
  cl <- a_[1]; st <- a_[2]; dcp <- prep_dc(dcl(cl, st)); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ])
  fit <- glm(as.formula(F_MAIN), data = m, family = binomial())
  # events per parameter
  ep_rows[[cl]] <- data.frame(class = cl, person_years = nrow(m), doctors = length(unique(m$id)), events = sum(m$ev), parameters = length(coef(fit)), events_per_parameter = round(sum(m$ev) / length(coef(fit)), 2), converged = fit$converged)
  # GVIF
  X <- model.matrix(as.formula(sub("ev", "", F_MAIN)), m)[, -1, drop = FALSE]; terms_ <- attr(model.matrix(as.formula(sub("ev", "", F_MAIN)), m), "assign")[-1]
  tl <- attr(terms(as.formula(sub("ev", "", F_MAIN))), "term.labels"); gv <- gvif(X, tl[terms_]); gv$class <- cl; vif_rows[[cl]] <- gv
  # correlations (doctor level, doctors in the model)
  dd <- dcp[dcp$id %in% m$id, ]; vars <- c(lvol = "ln baseline volume", lother = "ln other makers' payments (class table)", lbios = "ln biosimilar-side payments", Az = "placebo A (per SD)", Bz = "placebo B (per SD)", Ean = "any originator payment")
  for (v in names(vars)) cor_rows[[paste(cl, v)]] <- data.frame(class = cl, exposure = "ln(1+originator-maker $, 2019)", other = vars[[v]], pearson = cor(dd$Eb, dd[[v]]), spearman = cor(dd$Eb, dd[[v]], method = "spearman"), doctors = nrow(dd))
  # categories: zero events or zero non-events
  for (f in c("yr", "sp", "dec")) { tb <- table(m[[f]], m$ev); cat_rows[[paste(cl, f)]] <- data.frame(class = cl, factor = f, category = rownames(tb), person_years = rowSums(tb), events = tb[, "1"], non_events = tb[, "0"], zero_events = tb[, "1"] == 0, zero_non_events = tb[, "0"] == 0, row.names = NULL) }
  # influence: drop doctors in the top 1% of exposure (among model doctors); deciles/volume as in main
  est <- function(mm, lab) { fm <- glm(as.formula(F_MAIN), data = mm, family = binomial()); V <- vc_cl(fm, mm$id); b <- coef(fm)["E"]; s <- sqrt(V["E", "E"]); data.frame(class = cl, version = lab, doctors = length(unique(mm$id)), events = sum(mm$ev), OR = exp(b), OR_lo97.5 = exp(b - Z975 * s), OR_hi97.5 = exp(b + Z975 * s), converged = fm$converged) }
  cut1 <- quantile(dd$Eb, 0.99); drop_ids <- dd$id[dd$Eb > cut1]
  infl_rows[[cl]] <- rbind(est(m, "main (all doctors)"), est(m[!m$id %in% drop_ids, ], sprintf("drop top 1%% of exposure (%d doctors, exposure above %.2f in ln units)", length(drop_ids), cut1)))
  # linearity
  pay <- dd$pay_orig_2019; qs <- quantile(pay[pay > 0], c(.25, .5, .75)); m$grp <- cut(m$pay_orig_2019, c(-Inf, 0, qs, Inf), labels = c("none", "Q1", "Q2", "Q3", "Q4 (top)"), right = TRUE)
  m$grp <- factor(ifelse(m$pay_orig_2019 == 0, "none", ifelse(m$pay_orig_2019 <= qs[1], "Q1", ifelse(m$pay_orig_2019 <= qs[2], "Q2", ifelse(m$pay_orig_2019 <= qs[3], "Q3", "Q4 (top)")))), levels = c("none", "Q1", "Q2", "Q3", "Q4 (top)"))
  fq <- glm(ev ~ grp + yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); Vq <- vc_cl(fq, m$id); b <- coef(fq); s <- sqrt(diag(Vq)); k <- grep("^grp", names(b))
  lin_rows[[paste(cl, "q")]] <- data.frame(class = cl, check = "quartiles of payees vs no payment (OR, 97.5%)", term = sub("grp", "", names(b)[k]), est = exp(b[k]), lo = exp(b[k] - Z975 * s[k]), hi = exp(b[k] + Z975 * s[k]), p = 2 * pnorm(-abs(b[k] / s[k])), n_doctors_in_group = as.vector(table(dd$pay_orig_2019 == 0)[1] * NA), row.names = NULL)
  m$E2 <- m$E^2; f2 <- glm(ev ~ E + E2 + yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); V2 <- vc_cl(f2, m$id); b2 <- coef(f2); s2 <- sqrt(diag(V2))
  lin_rows[[paste(cl, "quad")]] <- data.frame(class = cl, check = "quadratic term in ln(1+$) (log-odds, 97.5%)", term = c("E", "E squared"), est = b2[c("E", "E2")], lo = b2[c("E", "E2")] - Z975 * s2[c("E", "E2")], hi = b2[c("E", "E2")] + Z975 * s2[c("E", "E2")], p = 2 * pnorm(-abs(b2[c("E", "E2")] / s2[c("E", "E2")])), n_doctors_in_group = NA, row.names = NULL)
  m$any <- as.numeric(m$pay_orig_2019 > 0); f3 <- glm(ev ~ E + any + yr + sp + factor(dec) + lother + lbios, data = m, family = binomial()); V3 <- vc_cl(f3, m$id); b3 <- coef(f3); s3 <- sqrt(diag(V3))
  lin_rows[[paste(cl, "hur")]] <- data.frame(class = cl, check = "E plus any-payment indicator (log-odds, 97.5%)", term = c("E", "any payment"), est = b3[c("E", "any")], lo = b3[c("E", "any")] - Z975 * s3[c("E", "any")], hi = b3[c("E", "any")] + Z975 * s3[c("E", "any")], p = 2 * pnorm(-abs(b3[c("E", "any")] / s3[c("E", "any")])), n_doctors_in_group = NA, row.names = NULL)
  # group sizes among model doctors for the quartile table
  gs <- table(factor(ifelse(dd$pay_orig_2019 == 0, "none", ifelse(dd$pay_orig_2019 <= qs[1], "Q1", ifelse(dd$pay_orig_2019 <= qs[2], "Q2", ifelse(dd$pay_orig_2019 <= qs[3], "Q3", "Q4 (top)")))), levels = c("none", "Q1", "Q2", "Q3", "Q4 (top)")))
  lin_rows[[paste(cl, "gs")]] <- data.frame(class = cl, check = "doctors per payment group (model doctors)", term = names(gs), est = as.vector(gs), lo = NA, hi = NA, p = NA, n_doctors_in_group = NA, row.names = NULL)
}
wr <- function(l, n) { x <- do.call(rbind, l); rownames(x) <- NULL; x$n_doctors_in_group <- NULL; write.csv(x, file.path(od, paste0("results_06_", n, "_", TAG, ".csv")), row.names = FALSE); x }
ep <- wr(ep_rows, "hazard_events_per_param"); vif <- wr(vif_rows, "hazard_vif"); cr <- wr(cor_rows, "hazard_correlations"); ct <- wr(cat_rows, "hazard_categories"); inf <- wr(infl_rows, "hazard_leave_out_top1pct"); li <- wr(lin_rows, "hazard_linearity")
## gradient diagnostics
gd <- list()
for (a_ in CL) {
  cl <- a_[1]; st <- a_[2]; dcx <- prep_dc(dcl(cl, st)); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year >= 2020, ]
  m <- merge(yy[, c("id", "year", "biosimilar_share", "units_total")], dcx, by = "id"); m$yr <- factor(m$year); m$spyr <- interaction(m$sp, m$yr); wvec_all <- m$base_units / mean(m$base_units)
  rhs <- "E + yr + spyr + factor(dec) + lother + lbios"
  for (wt in c("weighted", "unweighted")) for (f in c("ols", "frac")) {
    wvec <- if (wt == "weighted") wvec_all else NULL
    fit <- if (f == "ols") lm(as.formula(paste("biosimilar_share ~", rhs)), data = m, weights = wvec) else suppressWarnings(glm(as.formula(paste("biosimilar_share ~", rhs)), data = m, family = quasibinomial(), weights = wvec, control = glm.control(maxit = 100)))
    fv <- fitted(fit); y <- m$biosimilar_share
    rs <- if (f == "ols") residuals(fit) else residuals(fit, type = "pearson"); wv <- if (is.null(wvec)) rep(1, length(rs)) else wvec
    if (f == "ols") rs <- rs * sqrt(wv)    # weighted residual for the weighted fit
    z <- (rs - mean(rs)) / sd(rs); sk <- mean(z^3); ku <- mean(z^4) - 3
    gd[[length(gd) + 1]] <- data.frame(class = cl, estimator = ifelse(f == "ols", "OLS", "fractional logit"), weights = wt, rows = nrow(m), skewness = sk, excess_kurtosis = ku, share_abs_std_resid_gt3 = mean(abs(z) > 3), max_abs_std_resid = max(abs(z)),
      share_outcome_exactly_0 = mean(y == 0), share_outcome_exactly_1 = mean(y == 1), share_fitted_below_0 = mean(fv < 0), share_fitted_above_1 = mean(fv > 1), share_fitted_within_0.001_of_0 = mean(fv < 0.001), share_fitted_within_0.001_of_1 = mean(fv > 0.999), converged = if (f == "ols") TRUE else fit$converged)
  }
}
gd <- wr(gd, "gradient_residuals_bounds")
options(width = 250, digits = 3); for (n in c("ep", "vif", "cr", "inf", "li", "gd")) { cat("\n##", n, "\n"); print(get(n), row.names = FALSE) }
ct2 <- ct[ct$zero_events | ct$zero_non_events, ]; cat("\n## categories with zero events or zero non-events\n"); print(ct2, row.names = FALSE)
