# Estimation of the frozen specifications (docs/spec_freeze_20261126.md, amendments A1-A4). Associations only.
# Usage: Rscript scripts/43_estimate_frozen_specs.R <extract_dir> <out_dir>
# Inputs: anonymous-id extracts (no NPI). Outputs: aggregate CSVs only (coefficients, counts), no doctor-level rows.
suppressMessages({library(sandwich); library(lmtest)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; dir.create(od, showWarnings = FALSE, recursive = TRUE)
TAG <- "20261127"
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975)
log_lines <- character(); note <- function(...) { s <- paste0(...); log_lines <<- c(log_lines, s); cat(s, "\n") }
specs_run <- 0
## ---------- helpers ----------
coef_tab <- function(fit, vc, z, label, extra = list()) {
  b <- coef(fit); se <- sqrt(diag(vc)); keep <- !is.na(b)
  data.frame(c(extra, list(model = label)), term = names(b)[keep], est = b[keep], se = se[keep],
             lo = b[keep] - z * se[keep], hi = b[keep] + z * se[keep], stringsAsFactors = FALSE, row.names = NULL)
}
fitglm <- function(f, data, fam = binomial(), w = NULL) {
  warns <- character()
  fit <- withCallingHandlers(tryCatch(glm(f, data = data, family = fam), error = function(e) e),
                             warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") })
  list(fit = fit, warns = unique(warns))
}
mk_deciles <- function(v, n = 10) { q <- unique(quantile(v, seq(0, 1, length.out = n + 1), na.rm = TRUE)); as.integer(cut(v, q, include.lowest = TRUE)) }
sdpay <- function(x) sd(x[x > 0])                       # SD of ln(1+$) among payees (2019 baseline), within class-stratum
## ---------- person-year builders ----------
build_py <- function(dc, yy, thr = 0.5, event = "share", risk = "visible", exposure = "base") {
  # dc: doctors (one class-stratum); yy: doctor-year rows. One row per at-risk doctor-year t>=2020 until the first event year.
  yy <- yy[yy$year >= 2020, ]; yy <- yy[order(yy$id, yy$year), ]
  yy <- merge(yy, dc[, c("id", "base_units")], by = "id")
  ev <- switch(event, share = yy$biosimilar_share >= thr, first = yy$units_biosimilar > 0, fixed = yy$units_biosimilar >= thr * yy$base_units)
  yy$ev <- as.integer(ev)
  if (risk == "gaps_noevent") {                          # every at-risk doctor-year 2020-2024 present; missing = no event
    g <- expand.grid(id = dc$id, year = 2020:2024); g <- merge(g, yy[, c("id", "year", "ev")], by = c("id", "year"), all.x = TRUE); g$ev[is.na(g$ev)] <- 0L; yy <- g
  } else if (risk == "censor_gap") {                     # keep consecutive visible years from 2020 only
    yy <- do.call(rbind, lapply(split(yy, yy$id), function(s) { k <- cumsum(c(TRUE, diff(s$year) == 1)) == seq_along(s$year); if (s$year[1] != 2020) s[0, ] else s[k, ] }))
  }
  yy <- yy[order(yy$id, yy$year), ]
  yy$prior <- ave(yy$ev, yy$id, FUN = function(v) cumsum(v) - v)   # events before this row
  yy <- yy[yy$prior == 0, ]; yy$prior <- NULL
  m <- merge(yy[, c("id", "year", "ev")], dc, by = "id"); m$yr <- factor(m$year)
  if (exposure == "yearly") m$E <- log1p(sapply(seq_len(nrow(m)), function(i) m[i, paste0("pay_orig_", m$year[i] - 1)]))
  m
}
prep_dc <- function(dc, exposure = "base") {
  dc$E <- switch(exposure, base = log1p(dc$pay_orig_2019), avg3 = log1p(dc$pay_orig_avg3), any = as.numeric(dc$pay_orig_2019 > 0), log1p(dc$pay_orig_2019))
  dc$Eb <- log1p(dc$pay_orig_2019); sdE <- sdpay(dc$Eb)
  dc$Ez <- dc$Eb / sdE; dc$Az <- log1p(dc$placeboA_2019) / sdpay(log1p(dc$placeboA_2019)); dc$Bz <- log1p(dc$placeboB_2019) / sdpay(log1p(dc$placeboB_2019))
  dc$Ean <- as.numeric(dc$pay_orig_2019 > 0); dc$Aan <- as.numeric(dc$placeboA_2019 > 0); dc$Ban <- as.numeric(dc$placeboB_2019 > 0)
  dc$lother <- log1p(dc$pay_other_2019); dc$lbios <- log1p(dc$pay_bios_2019); dc$lvol <- log(dc$base_units)
  dc$dec <- mk_deciles(dc$base_units, 10); dc$quint <- mk_deciles(dc$base_units, 5)
  dc$sp <- factor(dc$spec); attr(dc, "sdE") <- sdE; dc
}
rhs_base <- function(E = "E", volume = "factor(dec)", state = FALSE, other = TRUE, nsp = 2)
  paste(c(E, "yr", if (nsp > 1) "sp", volume, if (other) "lother", "lbios", if (state) "factor(state)"), collapse = " + ")
vc_cl <- function(fit, cl) sandwich::vcovCL(fit, cluster = cl, type = "HC1")
CLASSES <- list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"))
## ---------- 1. SAMPLE CHECK (frozen counts) ----------
chk <- do.call(rbind, lapply(list(c("bevacizumab", "oncology (hem-onc + medical oncology)", 387, 220), c("rituximab", "oncology (hem-onc + medical oncology)", 982, 492), c("rituximab", "rheumatology", 367, 25)), function(a) {
  dc <- D[D$drug_class == a[1] & D$stratum == a[2], ]; yy <- Y[Y$id %in% dc$id & Y$drug_class == a[1] & Y$year >= 2020, ]
  data.frame(class = a[1], stratum = a[2], at_risk = nrow(dc), events_50 = length(unique(yy$id[yy$biosimilar_share >= 0.5])), frozen_at_risk = a[3], frozen_events = a[4])}))
write.csv(chk, file.path(od, paste0("results_00_sample_check_R_", TAG, ".csv")), row.names = FALSE); print(chk)
if (any(chk$at_risk != chk$frozen_at_risk | chk$events_50 != chk$frozen_events)) stop("sample counts differ from the freeze")
## ---------- 2. HAZARD ----------
haz_rows <- list(); haz_meta <- list(); supp <- list()
run_haz <- function(cl, st, label, dcx, thr = 0.5, event = "share", risk = "visible", exposure = "base", rhs = NULL, state = FALSE, volume = "factor(dec)", cluster = "id", z = Z975, nsp = 2) {
  specs_run <<- specs_run + 1
  dcp <- prep_dc(dcx, exposure); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ], thr, event, risk, exposure)
  if (is.null(rhs)) rhs <- rhs_base("E", volume, state, TRUE, nsp)
  r <- fitglm(as.formula(paste("ev ~", rhs)), m)
  meta <- data.frame(class = cl, stratum = st, model = label, thr = thr, event = event, risk = risk, exposure = exposure, N_rows = nrow(m), N_doctors = length(unique(m$id)), events = sum(m$ev), stringsAsFactors = FALSE)
  if (inherits(r$fit, "error")) { meta$params <- NA; meta$converged <- FALSE; meta$notes <- paste("ERROR:", conditionMessage(r$fit)); return(list(meta = meta, tab = NULL, fit = NULL, m = m)) }
  fit <- r$fit; meta$params <- sum(!is.na(coef(fit))); meta$events_per_param <- round(sum(m$ev) / meta$params, 1); meta$converged <- fit$converged
  nx <- sum(fitted(fit) > 1 - 1e-6 | fitted(fit) < 1e-6); meta$notes <- paste(c(if (nx > 0) paste0(nx, " fitted probabilities within 1e-6 of 0 or 1 (near-separation)"), if (any(is.na(coef(fit)))) "aliased terms dropped", r$warns), collapse = "; ")
  vc <- tryCatch(vc_cl(fit, m[[cluster]]), error = function(e) NULL)
  if (is.null(vc)) { meta$notes <- paste(meta$notes, "cluster vcov failed"); return(list(meta = meta, tab = NULL, fit = fit, m = m)) }
  if (any(is.na(diag(vc)) | diag(vc) < 0)) meta$notes <- paste(meta$notes, "some variances not positive: those standard errors are NaN")
  tab <- coef_tab(fit, vc, z, label, list(class = cl, stratum = st, thr = thr, event = event, risk = risk, exposure = exposure, cluster = cluster))
  tab$OR <- exp(tab$est); tab$OR_lo <- exp(tab$lo); tab$OR_hi <- exp(tab$hi)
  list(meta = meta, tab = tab, fit = fit, m = m, vc = vc)
}
store <- function(o) { haz_meta[[length(haz_meta) + 1]] <<- o$meta; if (!is.null(o$tab)) haz_rows[[length(haz_rows) + 1]] <<- o$tab }
dcl <- function(cl, st) D[D$drug_class == cl & D$stratum == st, ]
for (a in CLASSES) {
  cl <- a[1]; st <- a[2]; dcx <- dcl(cl, st)
  # empty-cell check: deciles with zero events or zero non-events in the main person-year data -> quintiles
  dcp <- prep_dc(dcx); m0 <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ])
  cells <- table(dec = m0$dec, ev = m0$ev); empty <- any(cells == 0)
  note("[", cl, "] empty-cell check (decile x event): ", if (empty) "EMPTY CELL: deciles collapsed to quintiles for the main model" else "no empty cell; deciles kept")
  vol <- if (empty) "factor(quint)" else "factor(dec)"
  main <- run_haz(cl, st, "MAIN (frozen, no state)", dcx, volume = vol); store(main)
  if (is.null(main$tab)) { print(main$meta); stop("main failed") }
  main_est <- main$tab$est[main$tab$term == "E"]; main_lo <- main$tab$lo[main$tab$term == "E"]; main_hi <- main$tab$hi[main$tab$term == "E"]
  # support-rule sensitivities (same outcome)
  s1 <- run_haz(cl, st, "SENS censor at first gap", dcx, risk = "censor_gap", volume = vol); store(s1)
  s2 <- run_haz(cl, st, "SENS every gap at risk, no event", dcx, risk = "gaps_noevent", volume = vol); store(s2)
  s3 <- run_haz(cl, st, "REPORTED fixed-denominator event (units >= 50% of baseline units; outside the rule)", dcx, event = "fixed", volume = vol); store(s3)
  g <- function(o) if (is.null(o$tab)) NA else o$tab$est[o$tab$term == "E"]
  a_ok <- main_hi < 0; b_ok <- !is.na(g(s1)) && !is.na(g(s2)) && sign(g(s1)) == sign(main_est) && sign(g(s2)) == sign(main_est) && g(s1) >= main_lo && g(s1) <= main_hi && g(s2) >= main_lo && g(s2) <= main_hi
  supp[[cl]] <- data.frame(class = cl, main_est = main_est, main_lo97.5 = main_lo, main_hi97.5 = main_hi, rule_a_interval_below_zero = a_ok, censor_gap_est = g(s1), every_gap_est = g(s2), rule_b_sensitivities_same_sign_inside_interval = b_ok, supported = a_ok && b_ok, fixed_denominator_est_not_in_rule = g(s3))
  # state-clustered, state indicators (A2), thresholds (A1 + frozen), first-row, exposures
  store(run_haz(cl, st, "SENS state-clustered SE", dcx, cluster = "state", volume = vol))
  store(run_haz(cl, st, "SENS with state indicators (A2)", dcx, state = TRUE, volume = vol))
  for (th in c(0.25, 0.30, 0.70, 0.75)) store(run_haz(cl, st, sprintf("THRESHOLD %d%%", round(th * 100)), dcx, thr = th, volume = vol))
  store(run_haz(cl, st, "EVENT first biosimilar row", dcx, event = "first", volume = vol))
  store(run_haz(cl, st, "EXPOSURE 3-year average 2017-2019", dcx, exposure = "avg3", volume = vol))
  store(run_haz(cl, st, "EXPOSURE any payment (0/1)", dcx, exposure = "any", volume = vol))
  store(run_haz(cl, st, "EXPOSURE yearly prior-year", dcx, exposure = "yearly", volume = vol))
  store(run_haz(cl, st, "ROBUST continuous ln volume instead of deciles", dcx, volume = "lvol"))
  store(run_haz(cl, st, "ROBUST decile x year interactions", dcx, rhs = paste("E + yr + sp + factor(dec) * yr + lother + lbios")))
  # placebo diagnostic (R6-S3): common scale per SD among payees, main + placebo in the same model, controls without ln(other makers)
  for (pb in c("A", "B")) {
    pz <- paste0(pb, "z"); pn <- paste0(pb, "an")
    for (ver in c("per SD among payees (ln(1+$))", "extensive margin (any payment 0/1)")) {
      Ex <- if (grepl("SD", ver)) "Ez" else "Ean"; Px <- if (grepl("SD", ver)) pz else pn
      rhs <- paste(c(Ex, Px, "yr", "sp", vol, "lbios"), collapse = " + ")
      o <- run_haz(cl, st, paste0("PLACEBO ", pb, " ", ver), dcx, rhs = rhs, volume = vol); store(o)
      if (!is.null(o$tab)) {
        b <- coef(o$fit); V <- o$vc; d <- b[Ex] - b[Px]; sd_ <- sqrt(V[Ex, Ex] + V[Px, Px] - 2 * V[Ex, Px])
        haz_meta[[length(haz_meta)]]$notes <- paste0(haz_meta[[length(haz_meta)]]$notes, " | DIFF main-placebo ", round(d, 4), " [", round(d - Z975 * sd_, 4), ", ", round(d + Z975 * sd_, 4), "] (97.5%)")
        haz_meta[[length(haz_meta)]]$diff <- d; haz_meta[[length(haz_meta)]]$diff_lo <- d - Z975 * sd_; haz_meta[[length(haz_meta)]]$diff_hi <- d + Z975 * sd_
      }
    }
  }
  # per-SD hazard ratio for the main exposure (same model, rescaled)
  store(run_haz(cl, st, "MAIN rescaled: E per SD among payees", dcx, rhs = rhs_base("Ez", vol, FALSE, TRUE, 2), volume = vol))
}
# rituximab rheumatology: exploratory, not powered (A4-iii)
{ dcx <- dcl("rituximab", "rheumatology"); store(run_haz("rituximab", "rheumatology", "RHEUM exploratory: E + ln volume only (25 events; not powered)", dcx, rhs = "E + lvol", nsp = 1)) }
meta_all <- do.call(rbind, lapply(haz_meta, function(x) { for (n in c("events_per_param", "diff", "diff_lo", "diff_hi")) if (is.null(x[[n]])) x[[n]] <- NA; x[, c("class", "stratum", "model", "thr", "event", "risk", "exposure", "N_rows", "N_doctors", "events", "params", "events_per_param", "converged", "notes", "diff", "diff_lo", "diff_hi")] }))
tab_all <- do.call(rbind, lapply(haz_rows, function(x) x[, intersect(names(x), c("class", "stratum", "model", "thr", "event", "risk", "exposure", "cluster", "term", "est", "se", "lo", "hi", "OR", "OR_lo", "OR_hi"))]))
write.csv(meta_all, file.path(od, paste0("results_01_hazard_models_", TAG, ".csv")), row.names = FALSE)
write.csv(tab_all, file.path(od, paste0("results_01_hazard_coefficients_", TAG, ".csv")), row.names = FALSE)
supp_all <- do.call(rbind, supp); write.csv(supp_all, file.path(od, paste0("results_01_hazard_support_rule_", TAG, ".csv")), row.names = FALSE); print(supp_all)
## Bonferroni: confirmatory family = H3 coefficient in two core classes, level 0.025 -> the 97.5% interval already reported in MAIN rows
## ---------- 3. GRADIENT (H1, robustness) ----------
gr_rows <- list(); gr_meta <- list(); att_rows <- list()
gdat <- function(cl, st, exposure = "base") {
  dcx <- prep_dc(dcl(cl, st), exposure); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year >= 2020, ]
  m <- merge(yy[, c("id", "year", "biosimilar_share", "units_total")], dcx, by = "id"); m$yr <- factor(m$year); m$k <- m$year - 2020
  m$Eyr <- log1p(sapply(seq_len(nrow(m)), function(i) m[i, paste0("pay_orig_", m$year[i] - 1)])); m$spyr <- interaction(m$sp, m$yr); m
}
run_gr <- function(cl, st, label, m, Ex = "E", extra = "", w = NULL, window = NULL, fam = c("ols", "frac"), z = Z95, vol = "factor(dec)", ctrl = TRUE) {
  for (f in fam) {
    specs_run <<- specs_run + 1
    mm <- if (is.null(window)) m else m[m$k %in% window, ]
    ww <- if (is.null(w)) NULL else if (is.character(w)) mm[[w]] else w; if (!is.null(ww)) ww <- ww / mean(ww)   # rescaled to mean 1: numerical only, same estimator
    rhs <- paste(c(Ex, extra, "yr", "spyr", vol, if (ctrl) c("lother", "lbios")), collapse = " + ")
    rhs <- gsub("\\+ +\\+", "+", rhs)
    fit <- if (f == "ols") tryCatch(lm(as.formula(paste("biosimilar_share ~", rhs)), data = mm, weights = ww), error = function(e) e)
           else tryCatch(suppressWarnings(glm(as.formula(paste("biosimilar_share ~", rhs)), data = mm, family = quasibinomial("logit"), weights = ww, control = glm.control(maxit = 100))), error = function(e) e)
    if (inherits(fit, "error")) { gr_meta[[length(gr_meta) + 1]] <<- data.frame(class = cl, stratum = st, model = label, estimator = f, N_rows = nrow(mm), N_doctors = length(unique(mm$id)), converged = FALSE, notes = conditionMessage(fit)); next }
    vc <- tryCatch(vc_cl(fit, mm$id), error = function(e) NULL); if (is.null(vc)) next
    tb <- coef_tab(fit, vc, z, label, list(class = cl, stratum = st, estimator = f))
    keep_terms <- trimws(strsplit(paste(Ex, extra, sep = " + "), "\\+")[[1]]); keep_terms <- keep_terms[keep_terms != ""]; tb <- tb[tb$term %in% keep_terms, ]
    gr_rows[[length(gr_rows) + 1]] <<- tb
    gr_meta[[length(gr_meta) + 1]] <<- data.frame(class = cl, stratum = st, model = label, estimator = f, N_rows = nrow(mm), N_doctors = length(unique(mm$id)), converged = if (f == "ols") TRUE else fit$converged, notes = "")
  }
}
cons <- list()
for (a in CLASSES) {
  cl <- a[1]; st <- a[2]; m <- gdat(cl, st); m$w <- m$base_units
  run_gr(cl, st, "GRADIENT baseline E, weighted by baseline units (main)", m, w = "w")
  run_gr(cl, st, "GRADIENT baseline E, unweighted", m)
  run_gr(cl, st, "GRADIENT yearly prior-year exposure, weighted", m, Ex = "Eyr", w = "w")
  run_gr(cl, st, "GRADIENT yearly prior-year exposure, unweighted", m, Ex = "Eyr")
  m3 <- gdat(cl, st, "avg3"); m3$w <- m3$base_units
  run_gr(cl, st, "GRADIENT 3-year average exposure, weighted", m3, w = "w"); run_gr(cl, st, "GRADIENT 3-year average exposure, unweighted", m3)
  # event study, baseline fixed: beta_k for k = 0..4 (k = 3, 4 flagged)
  for (k in 0:4) { m[[paste0("Ek", k)]] <- m$E * (m$k == k) }
  ek <- paste0("Ek", 0:4)
  run_gr(cl, st, "EVENT STUDY baseline E x k (k=0..2 primary; k=3,4 flagged), weighted", m, Ex = ek[1], extra = paste(ek[-1], collapse = " + "), w = "w")
  run_gr(cl, st, "EVENT STUDY baseline E x k, unweighted", m, Ex = ek[1], extra = paste(ek[-1], collapse = " + "))
  for (k in 0:4) { m[[paste0("Eyk", k)]] <- m$Eyr * (m$k == k) }
  eyk <- paste0("Eyk", 0:4)
  run_gr(cl, st, "EVENT STUDY yearly exposure x k, weighted", m, Ex = eyk[1], extra = paste(eyk[-1], collapse = " + "), w = "w")
  # attrition check: does E predict still being visible in year t? (visible = row present) + IPW sensitivity
  dcp <- prep_dc(dcl(cl, st)); g <- expand.grid(id = dcp$id, year = 2020:2024); vis <- unique(Y[Y$drug_class == cl & Y$year >= 2020, c("id", "year")]); vis$v <- 1
  g <- merge(g, vis, by = c("id", "year"), all.x = TRUE); g$v[is.na(g$v)] <- 0; g <- merge(g, dcp, by = "id"); g$yr <- factor(g$year)
  af <- glm(v ~ E + yr + sp + factor(dec) + lother + lbios, data = g, family = binomial()); avc <- vc_cl(af, g$id)
  tb <- coef_tab(af, avc, Z95, "ATTRITION: visible in year t on baseline E", list(class = cl, stratum = st)); att_rows[[length(att_rows) + 1]] <- tb[tb$term == "E", ]
  g$p <- fitted(af); m <- merge(m, g[, c("id", "year", "p")], by = c("id", "year")); m$wipw <- m$base_units / m$p; m$ipw <- 1 / m$p
  run_gr(cl, st, "GRADIENT IPW (inverse of visibility probability), weighted by baseline units", m, w = "wipw"); run_gr(cl, st, "GRADIENT IPW, unweighted", m, w = "ipw")
  # placebos on the common scale, main + placebo in one model; controls without ln(other makers)
  for (pb in c("A", "B")) for (ver in c("sd", "ext")) {
    Ex <- if (ver == "sd") "Ez" else "Ean"; Px <- if (ver == "sd") paste0(pb, "z") else paste0(pb, "an")
    for (f in c("ols", "frac")) {
      specs_run <- specs_run + 1; rhs <- paste(c(Ex, Px, "yr", "spyr", "factor(dec)", "lbios"), collapse = " + ")
      fit <- if (f == "ols") lm(as.formula(paste("biosimilar_share ~", rhs)), data = m, weights = m$w / mean(m$w)) else suppressWarnings(glm(as.formula(paste("biosimilar_share ~", rhs)), data = m, family = quasibinomial("logit"), weights = m$w / mean(m$w), control = glm.control(maxit = 100)))
      if (f == "frac" && !fit$converged) note("[", cl, "] placebo ", pb, " ", ver, " fractional logit did not converge")
      V <- vc_cl(fit, m$id); b <- coef(fit); d <- b[Ex] - b[Px]; s <- sqrt(V[Ex, Ex] + V[Px, Px] - 2 * V[Ex, Px])
      gr_rows[[length(gr_rows) + 1]] <- data.frame(class = cl, stratum = st, estimator = f, model = paste0("PLACEBO ", pb, " ", if (ver == "sd") "per SD" else "extensive margin", " (weighted)"), term = c(Ex, Px, "DIFF main - placebo"), est = c(b[Ex], b[Px], d), se = c(sqrt(V[Ex, Ex]), sqrt(V[Px, Px]), s),
        lo = c(b[Ex] - Z975 * sqrt(V[Ex, Ex]), b[Px] - Z975 * sqrt(V[Px, Px]), d - Z975 * s), hi = c(b[Ex] + Z975 * sqrt(V[Ex, Ex]), b[Px] + Z975 * sqrt(V[Px, Px]), d + Z975 * s), row.names = NULL)
    }
  }
}
gr_tab <- do.call(rbind, lapply(gr_rows, function(x) x[, c("class", "stratum", "estimator", "model", "term", "est", "se", "lo", "hi")]))
write.csv(gr_tab, file.path(od, paste0("results_02_gradient_coefficients_", TAG, ".csv")), row.names = FALSE)
write.csv(do.call(rbind, lapply(gr_meta, function(x) x[, c("class", "stratum", "model", "estimator", "N_rows", "N_doctors", "converged", "notes")])), file.path(od, paste0("results_02_gradient_models_", TAG, ".csv")), row.names = FALSE)
write.csv(do.call(rbind, att_rows), file.path(od, paste0("results_02_attrition_", TAG, ".csv")), row.names = FALSE)
## ---------- 4. WELCH (exploratory) ----------
wl <- list()
for (cl in c("bevacizumab", "rituximab")) for (gp in c("oncology", "rheumatology", "ophthalmology", "other")) {
  x <- DA[DA$drug_class == cl & DA$group == gp, ]; if (!nrow(x)) next
  pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], 0.75)
  x$grp <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid"))
  n_top <- sum(x$grp == "top"); n_none <- sum(x$grp == "none")
  row <- data.frame(class = cl, group = gp, n_doctors = nrow(x), n_top = n_top, n_none = n_none, q3_cutoff_usd = unname(q3), tested = n_top >= 100 & n_none >= 100)
  if (row$tested) {
    x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA); a <- x$sh[x$grp == "top" & !is.na(x$sh)]; b <- x$sh[x$grp == "none" & !is.na(x$sh)]
    specs_run <- specs_run + 1; tt <- t.test(a, b, var.equal = FALSE)
    row <- cbind(row, data.frame(n_top_obs = length(a), n_none_obs = length(b), mean_top = mean(a), mean_none = mean(b), median_top = median(a), median_none = median(b), any_bios_top = mean(a > 0), any_bios_none = mean(b > 0),
      diff = unname(tt$estimate[1] - tt$estimate[2]), ci95_lo = tt$conf.int[1], ci95_hi = tt$conf.int[2], t = unname(tt$statistic), df = unname(tt$parameter), p_two_sided = tt$p.value))
  }
  wl[[length(wl) + 1]] <- row
}
wl <- do.call(rbind, lapply(wl, function(r) { for (n in c("n_top_obs", "n_none_obs", "mean_top", "mean_none", "median_top", "median_none", "any_bios_top", "any_bios_none", "diff", "ci95_lo", "ci95_hi", "t", "df", "p_two_sided")) if (is.null(r[[n]])) r[[n]] <- NA; r }))
write.csv(wl, file.path(od, paste0("results_03_welch_", TAG, ".csv")), row.names = FALSE)
## ---------- 5. CHI-SQUARE (exploratory) ----------
ch <- list(); chb <- list()
for (a in list(c("bevacizumab", "oncology (hem-onc + medical oncology)"), c("rituximab", "oncology (hem-onc + medical oncology)"), c("rituximab", "rheumatology"))) {
  cl <- a[1]; st <- a[2]; dcx <- dcl(cl, st); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year %in% 2020:2022, ]
  pay <- dcx$pay_orig_2019; qs <- quantile(pay[pay > 0], c(0.25, 0.5, 0.75)); dcx$grp <- ifelse(pay == 0, "0 none", ifelse(pay <= qs[1], "1 Q1", ifelse(pay <= qs[2], "2 Q2", ifelse(pay <= qs[3], "3 Q3", "4 Q4 (top)"))))
  obs <- unique(yy$id); adopt <- unique(yy$id[yy$biosimilar_share >= 0.5])
  dcx$status <- ifelse(dcx$id %in% adopt, "adopter", ifelse(dcx$id %in% obs, "non-adopter", "not observed"))
  tb <- table(group = dcx$grp, status = dcx$status); write.csv(as.data.frame(tb), file.path(od, paste0("results_04_chisq_table_", cl, "_", substr(st, 1, 4), "_", TAG, ".csv")), row.names = FALSE)
  o <- tb[, c("adopter", "non-adopter"), drop = FALSE]; specs_run <- specs_run + 1; ct <- suppressWarnings(chisq.test(o))
  top <- dcx[dcx$grp == "4 Q4 (top)", ]; non <- dcx[dcx$grp == "0 none", ]
  rd <- function(sa, sb, na, nb) { p1 <- sa / na; p0 <- sb / nb; d <- p1 - p0; se <- sqrt(p1 * (1 - p1) / na + p0 * (1 - p0) / nb); c(d, d - Z95 * se, d + Z95 * se) }
  topO <- top[top$status != "not observed", ]; nonO <- non[non$status != "not observed", ]
  r1 <- rd(sum(topO$status == "adopter"), sum(nonO$status == "adopter"), nrow(topO), nrow(nonO))
  r_hi <- rd(sum(top$status != "non-adopter"), sum(non$status == "adopter"), nrow(top), nrow(non))   # not-observed top = adopters, none = non-adopters (extreme)
  r_lo <- rd(sum(top$status == "adopter"), sum(non$status != "non-adopter"), nrow(top), nrow(non))
  ch[[length(ch) + 1]] <- data.frame(class = cl, stratum = st, n_observed = sum(o), n_not_observed = sum(dcx$status == "not observed"), chisq = unname(ct$statistic), df = unname(ct$parameter), p = ct$p.value, min_expected = min(ct$expected),
    rd_top_vs_none_observed = r1[1], rd_lo95 = r1[2], rd_hi95 = r1[3], bound_min_rd = r_lo[1], bound_max_rd = r_hi[1])
}
write.csv(do.call(rbind, ch), file.path(od, paste0("results_04_chisq_", TAG, ".csv")), row.names = FALSE)
note("Specifications run (models and tests, counted in this script): ", specs_run)
writeLines(c(log_lines, paste("Specifications run:", specs_run), capture.output(sessionInfo())), file.path(od, paste0("results_run_log_", TAG, ".txt")))
