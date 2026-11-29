# Reproduces the two A11 specialty-by-year models (scripts/50; no new specification) to list every specialty and specialty-by-year term:
# estimated or dropped (aliased) for collinearity, with coefficient and doctor-clustered SE. Stops unless the E odds ratios equal the stored A11 values.
# Usage: Rscript scripts/51_specialty_by_year_terms.R <extract_dir> <out_tables_dir>. Anonymous extract; aggregate output only.
suppressMessages({library(sandwich)})
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]
out_csv <- file.path(od, "results_11b_specialty_by_year_terms_20261128.csv"); if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
D <- read.csv(file.path(ex, "doctors.csv"), stringsAsFactors = FALSE); Y <- read.csv(file.path(ex, "doctor_year.csv"), stringsAsFactors = FALSE)
Z975 <- qnorm(1 - 0.025 / 2); Z95 <- qnorm(0.975)
src <- readLines("scripts/43_estimate_frozen_specs.R"); i <- grep("^## ---------- helpers", src); j <- grep("^## ---------- 1. SAMPLE CHECK", src); eval(parse(text = src[i:(j - 1)]))
A <- read.csv(file.path(od, "results_11_specialty_by_year_and_a10_details_20261128.csv"), stringsAsFactors = FALSE)
res <- list()
for (a in CLASSES) {
  cl <- a[1]; dcp <- prep_dc(D[D$drug_class == cl & D$stratum == a[2], ]); m <- build_py(dcp, Y[Y$id %in% dcp$id & Y$drug_class == cl, ])
  vol <- if (any(table(m$dec, m$ev) == 0)) "factor(quint)" else "factor(dec)"
  f <- suppressWarnings(glm(as.formula(paste("ev ~ E + yr * sp +", vol, "+ lother + lbios")), data = m, family = binomial()))
  s <- A$OR[grepl("^A11", A$item) & A$class == cl]; if (abs(exp(coef(f)[["E"]]) - s) > 1e-6) stop("A11 model not reproduced")
  b <- coef(f); V <- vcovCL(f, cluster = m$id, type = "HC1"); np <- sum(!is.na(b))
  cells <- as.data.frame(table(year = m$year, spec = m$sp, switch = m$ev))
  cat(sprintf("%s: E OR %.4f = stored %.4f; parameters estimated %d of %d terms; dropped: %s\n", cl, exp(b[["E"]]), s, np, length(b), paste(names(b)[is.na(b)], collapse = ", ")))
  for (tm in grep("^sp|^yr|:sp", names(b), value = TRUE)) {
    est <- b[[tm]]; se <- if (is.na(est)) NA else sqrt(V[tm, tm])
    yr <- suppressWarnings(as.integer(sub("^yr(\\d{4}).*", "\\1", tm))); sp <- if (grepl("spMedical Oncology", tm)) "Medical Oncology" else NA
    dy <- if (!is.na(yr) && !is.na(sp)) sum(m$year == yr & m$sp == sp) else NA; sw <- if (!is.na(dy)) sum(m$ev[m$year == yr & m$sp == sp]) else NA
    res[[length(res) + 1]] <- data.frame(class = cl, term = tm, status = if (is.na(est)) "dropped (aliased: collinear)" else "estimated", est = est, se_doctor_clustered = se,
      parameters_estimated = np, terms_in_model = length(b), doctor_years_in_cell = dy, switches_in_cell = sw, stringsAsFactors = FALSE)
  }
  print(table(year = m$year, specialty = m$sp))
}
out <- do.call(rbind, res); write.csv(out, out_csv, row.names = FALSE); print(out[, c(1, 2, 3, 4, 5, 8, 9)], row.names = FALSE)
