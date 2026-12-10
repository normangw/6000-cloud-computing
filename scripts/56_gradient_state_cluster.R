# Post hoc, exploratory sensitivity (owner request 2026-12-10, review issue 5): the main post-launch gradient
# (scripts/43, "GRADIENT baseline E, weighted by baseline units (main)") with (a) standard errors clustered by STATE
# instead of doctor, and (b) state indicators added, doctor-clustered. Mirrors the hazard's A2 / state-cluster sensitivity.
# Associations only. Cannot make any result confirmatory.
# Usage: Rscript scripts/56_gradient_state_cluster.R <extract_dir> <out_dir>
# Inputs: anonymous-id extract from scripts/40 (no NPI). Output: aggregate coefficient CSV only.
suppressMessages({library(sandwich)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]
TAG <- "20261210"
outf <- file.path(od, paste0("results_14_gradient_state_cluster_", TAG, ".csv"))
if (file.exists(outf)) stop(outf, " exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
## helpers copied unchanged from scripts/43_estimate_frozen_specs.R
mk_deciles <- function(v, n = 10) { q <- unique(quantile(v, seq(0, 1, length.out = n + 1), na.rm = TRUE)); as.integer(cut(v, q, include.lowest = TRUE)) }
dcl <- function(cl, st) D[D$drug_class == cl & D$stratum == st, ]
prep_dc <- function(dc) {
  dc$E <- log1p(dc$pay_orig_2019); dc$lother <- log1p(dc$pay_other_2019); dc$lbios <- log1p(dc$pay_bios_2019)
  dc$dec <- mk_deciles(dc$base_units, 10); dc$sp <- factor(dc$spec); dc
}
gdat <- function(cl, st) {
  dcx <- prep_dc(dcl(cl, st)); yy <- Y[Y$id %in% dcx$id & Y$drug_class == cl & Y$year >= 2020, ]
  m <- merge(yy[, c("id", "year", "biosimilar_share", "units_total")], dcx, by = "id"); m$yr <- factor(m$year)
  m$spyr <- interaction(m$sp, m$yr); m$w <- m$base_units; m
}
Z95 <- qnorm(0.975); Z975 <- qnorm(1 - 0.025 / 2)
GATE <- c(bevacizumab = 4.60065608447997e-05, rituximab = -0.0153977093454728)   # results_02_gradient_coefficients_20261127.csv, OLS main
rows <- list()
for (cl in c("bevacizumab", "rituximab")) {
  st <- "oncology (hem-onc + medical oncology)"; m <- gdat(cl, st); ww <- m$w / mean(m$w)
  base <- "biosimilar_share ~ E + yr + spyr + factor(dec) + lother + lbios"
  for (f in c("ols", "frac")) {
    fit_main <- if (f == "ols") lm(as.formula(base), data = m, weights = ww) else
      suppressWarnings(glm(as.formula(base), data = m, family = quasibinomial("logit"), weights = ww, control = glm.control(maxit = 100)))
    if (f == "ols" && abs(coef(fit_main)["E"] - GATE[cl]) > 1e-8) stop("gate failed: ", cl, " main OLS E = ", coef(fit_main)["E"], " vs stored ", GATE[cl])
    fit_st <- if (f == "ols") lm(as.formula(paste(base, "+ factor(state)")), data = m, weights = ww) else
      suppressWarnings(glm(as.formula(paste(base, "+ factor(state)")), data = m, family = quasibinomial("logit"), weights = ww, control = glm.control(maxit = 100)))
    specs <- list(
      list(label = "main, doctor-clustered (reproduction)", fit = fit_main, cl = m$id),
      list(label = "main, state-clustered", fit = fit_main, cl = m$state),
      list(label = "state indicators, doctor-clustered", fit = fit_st, cl = m$id),
      list(label = "state indicators, state-clustered", fit = fit_st, cl = m$state))
    for (s in specs) {
      vc <- vcovCL(s$fit, cluster = s$cl, type = "HC1"); b <- coef(s$fit)["E"]; se <- sqrt(vc["E", "E"])
      rows[[length(rows) + 1]] <- data.frame(class = cl, stratum = st, estimator = f, model = s$label, term = "E", est = b, se = se,
        lo95 = b - Z95 * se, hi95 = b + Z95 * se, lo975 = b - Z975 * se, hi975 = b + Z975 * se,
        n_rows = nrow(m), n_doctors = length(unique(m$id)), n_clusters = length(unique(s$cl)),
        converged = if (f == "ols") TRUE else s$fit$converged, row.names = NULL)
    }
  }
}
res <- do.call(rbind, rows); write.csv(res, outf, row.names = FALSE)
print(res[, c("class", "estimator", "model", "est", "lo95", "hi95", "lo975", "hi975", "n_clusters")], digits = 4)
cat("gate passed; specifications run:", nrow(res) - 4, "(excluding the 4 reproductions)\n")
