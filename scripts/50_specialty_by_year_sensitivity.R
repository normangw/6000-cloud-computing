# A11 (docs/spec_freeze_20261126.md): one labelled sensitivity model, the frozen main yearly switching model with specialty-by-year effects
# (as the report's equation (5) wrote it), both oncology classes; plus derived numbers from stored A10 v2 results (no model fitted for those).
# Usage: Rscript scripts/50_specialty_by_year_sensitivity.R <extract_dir> <out_tables_dir>. Anonymous extract, aggregate output only.
suppressMessages({library(sandwich); library(lmtest)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; TAG <- "20261128"
out_csv <- file.path(od, paste0("results_11_specialty_by_year_and_a10_details_", TAG, ".csv")); if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975)
src <- readLines("scripts/43_estimate_frozen_specs.R"); i <- grep("^## ---------- helpers", src); j <- grep("^## ---------- 1. SAMPLE CHECK", src); eval(parse(text = src[i:(j - 1)]))
H <- read.csv(file.path(od, "results_01_hazard_coefficients_20261127.csv"), stringsAsFactors = FALSE)
res <- list(); add <- function(...) res[[length(res) + 1]] <<- data.frame(..., stringsAsFactors = FALSE)
for (a in CLASSES) {
  cl <- a[1]; dcp <- prep_dc(D[D$drug_class == cl & D$stratum == a[2], ]); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ])
  vol <- if (any(table(m$dec, m$ev) == 0)) "factor(quint)" else "factor(dec)"
  f0 <- glm(as.formula(paste("ev ~", rhs_base("E", vol, FALSE, TRUE, 2))), data = m, family = binomial())
  s <- H$OR[H$class == cl & H$stratum == a[2] & H$model == "MAIN (frozen, no state)" & H$term == "E"]
  if (abs(exp(coef(f0)[["E"]]) - s) > 1e-4) stop("frozen main model not reproduced") else cat(sprintf("gate %s OR %.4f = stored %.4f\n", cl, exp(coef(f0)[["E"]]), s))
  warns <- character()
  f <- withCallingHandlers(glm(as.formula(paste("ev ~ E + yr * sp +", vol, "+ lother + lbios")), data = m, family = binomial()), warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") })
  V <- vcovCL(f, cluster = m$id, type = "HC1"); b <- coef(f)[["E"]]; se <- sqrt(V["E", "E"]); al <- names(coef(f))[is.na(coef(f))]
  nx <- sum(fitted(f) > 1 - 1e-6 | fitted(f) < 1e-6); np <- sum(!is.na(coef(f)))
  note <- paste(c(sprintf("parameters %d; switches per parameter %.1f", np, sum(m$ev) / np), if (length(al)) paste("aliased:", paste(al, collapse = ", ")), if (nx) paste(nx, "fitted probabilities within 1e-6 of 0 or 1"), unique(warns)), collapse = "; ")
  add(item = "A11 SENS specialty-by-year (as equation (5) wrote it)", class = cl, term = "E", est = b, lo = b - Z975 * se, hi = b + Z975 * se, OR = exp(b), OR_lo = exp(b - Z975 * se), OR_hi = exp(b + Z975 * se), level = "97.5%", n_rows = nrow(m), switches = sum(m$ev), note = note)
  cat(sprintf("A11 %s: OR %.3f (97.5%% %.3f to %.3f); %s\n", cl, exp(b), exp(b - Z975 * se), exp(b + Z975 * se), note))
}
V2 <- read.csv(file.path(od, "results_10_followups_stage1_20261128_v2.csv"), stringsAsFactors = FALSE)
for (r in which(V2$analysis == "(4) pre-launch volume trend" & grepl("^delta", V2$term))) {
  se <- (V2$hi95[r] - V2$lo95[r]) / (2 * Z95)
  add(item = "A10 (4) lead: minimum detectable coefficient", class = V2$class[r], term = V2$term[r], est = V2$est[r], lo = V2$lo95[r], hi = V2$hi95[r], OR = NA, OR_lo = NA, OR_hi = NA, level = "95%",
      n_rows = V2$n_rows[r], switches = NA, note = sprintf("doctor-clustered SE %.4f; minimum detectable |delta| at 80%% power, two-sided 0.05 = 2.80 x SE = %.4f (log volume per log-dollar unit)", se, 2.80 * se))
}
for (r in which(V2$analysis == "D leads and placebo" & V2$term != "decision"))
  add(item = "A10 D coefficient in log-odds terms", class = V2$class[r], term = V2$term[r], est = V2$est[r], lo = V2$lo95[r], hi = V2$hi95[r], OR = exp(V2$est[r]), OR_lo = exp(V2$lo95[r]), OR_hi = exp(V2$hi95[r]), level = "95%",
      n_rows = V2$n_rows[r], switches = NA, note = "logit coefficient per log-dollar unit (taken from results_10 v2)")
write.csv(do.call(rbind, res), out_csv, row.names = FALSE); cat("specifications added: 2 (count 129 -> 131)\nwrote", out_csv, "\n")
