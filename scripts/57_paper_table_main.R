# Paper-style main regression table (owner request 2026-12-10: results formatted like an economics journal paper).
# Refits the four main columns already estimated in scripts/43 and scripts/56 and adds what a journal table needs:
# coefficients of the payment controls, R-squared, mean of the outcome, N, doctors and clusters. No new specification.
# Columns: (1) weighted OLS, doctor-clustered (main); (2) same, state-clustered; (3) + state indicators, state-clustered;
#          (4) fractional logit (logistic regression for shares), doctor-clustered.
# Associations only. Usage: Rscript scripts/57_paper_table_main.R <extract_dir> <out_dir>
suppressMessages({library(sandwich)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]
TAG <- "20261210"
outf <- file.path(od, paste0("results_15_paper_table_main_", TAG, ".csv"))
if (file.exists(outf)) stop(outf, " exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
## helpers copied unchanged from scripts/56_gradient_state_cluster.R (themselves from scripts/43)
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
GATE <- c(bevacizumab = 4.60065608447997e-05, rituximab = -0.0153977093454728)   # results_02, OLS main
wr2 <- function(f, w) { y <- f$model$biosimilar_share; mu <- sum(w * y) / sum(w); 1 - sum(w * residuals(f)^2) / sum(w * (y - mu)^2) }
rows <- list(); st <- "oncology (hem-onc + medical oncology)"
base <- "biosimilar_share ~ E + yr + spyr + factor(dec) + lother + lbios"
for (cl in c("rituximab", "bevacizumab")) {
  m <- gdat(cl, st); ww <- m$w / mean(m$w)
  f_ols <- lm(as.formula(base), data = m, weights = ww)
  if (abs(coef(f_ols)["E"] - GATE[cl]) > 1e-8) stop("gate failed: ", cl)
  f_st <- lm(as.formula(paste(base, "+ factor(state)")), data = m, weights = ww)
  f_fr <- suppressWarnings(glm(as.formula(base), data = m, family = quasibinomial("logit"), weights = ww, control = glm.control(maxit = 100)))
  cols <- list(list(col = 1, label = "OLS, doctor-clustered (main)", fit = f_ols, cl = m$id, r2 = wr2(f_ols, ww)),
               list(col = 2, label = "OLS, state-clustered", fit = f_ols, cl = m$state, r2 = wr2(f_ols, ww)),
               list(col = 3, label = "OLS + state indicators, state-clustered", fit = f_st, cl = m$state, r2 = wr2(f_st, ww)),
               list(col = 4, label = "fractional logit, doctor-clustered", fit = f_fr, cl = m$id, r2 = NA))
  for (s in cols) {
    vc <- vcovCL(s$fit, cluster = s$cl, type = "HC1")
    for (tm in c("E", "lother", "lbios")) {
      b <- unname(coef(s$fit)[tm]); se <- sqrt(vc[tm, tm])
      rows[[length(rows) + 1]] <- data.frame(class = cl, col = s$col, model = s$label, term = tm, est = b, se = se,
        p = 2 * pnorm(-abs(b / se)), r2 = s$r2, n_rows = nrow(m), n_doctors = length(unique(m$id)),
        n_clusters = length(unique(s$cl)), mean_y = mean(m$biosimilar_share), wmean_y = weighted.mean(m$biosimilar_share, m$w),
        sd_E = sd(m$E), row.names = NULL)
    }
  }
}
res <- do.call(rbind, rows); write.csv(res, outf, row.names = FALSE)
print(res[, c("class", "col", "term", "est", "se", "p", "r2", "n_rows", "n_clusters", "mean_y", "wmean_y")], digits = 4)
cat("gate passed\n")
