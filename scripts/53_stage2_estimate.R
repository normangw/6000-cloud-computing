# A10 Stage 2 (docs/spec_freeze_20261126.md): within-doctor, across-manufacturer comparison (A) and Amgen role reversal (F). OLS with doctor-by-year effects
# absorbed by within-doctor-year demeaning (singleton doctor-years carry no information and are dropped; point estimates unaffected), class-by-year effects,
# gamma_t ln(1 + baseline units) and delta_t no-baseline indicators; doctor-clustered HC1 errors. Usage: Rscript scripts/53_stage2_estimate.R <extract_dir> <out_tables_dir>
suppressMessages(library(sandwich))
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]
out_csv <- file.path(od, "results_12_stage2_models_20261129.csv"); if (file.exists(out_csv)) stop(out_csv, " exists; refusing to overwrite")
P <- read.csv(file.path(ex, "stage2_panel.csv"), stringsAsFactors = FALSE)
C <- read.csv(file.path(od, "results_12_stage2_counts_20261129.csv"), stringsAsFactors = FALSE); idc <- setNames(C$this_run, C$count)
Z <- qnorm(0.975); res <- list(); specs <- 0
fit_within <- function(d, xvars) {
  d$g <- paste(d$id, d$year); d <- d[ave(d$Y, d$g, FUN = length) >= 2, ]
  cy <- model.matrix(~ 0 + factor(paste(d$drug_class, d$year))); colnames(cy) <- paste0("cy_", sub("factor\\(paste\\(d\\$drug_class, d\\$year\\)\\)", "", colnames(cy)))
  yrs <- sort(unique(d$year)); cu <- sapply(yrs, function(y) d$lnUbase * (d$year == y)); cn <- sapply(yrs, function(y) d$nobase * (d$year == y))
  colnames(cu) <- paste0("lnUbase_x_", yrs); colnames(cn) <- paste0("nobase_x_", yrs)
  X <- cbind(as.matrix(d[, xvars, drop = FALSE]), cy, cu, cn)
  dm <- function(v) v - ave(v, d$g)
  Xd <- apply(X, 2, dm); yd <- dm(d$Y); keep <- apply(Xd, 2, function(v) any(abs(v) > 1e-10))
  dropped_novar <- colnames(Xd)[!keep]; Xd <- Xd[, keep, drop = FALSE]
  f <- lm(yd ~ 0 + Xd); b <- coef(f); names(b) <- sub("^Xd", "", names(b)); al <- names(b)[is.na(b)]
  V <- vcovCL(f, cluster = d$id, type = "HC1"); dimnames(V) <- list(sub("^Xd", "", rownames(V)), sub("^Xd", "", colnames(V)))
  cells <- aggregate(Y ~ drug_class + year, d, function(v) c(all0 = all(v == 0), all1 = all(v == 1)))
  flat <- with(cells, paste0(drug_class, " ", year, ifelse(Y[, "all0"], " (all shares 0)", " (all shares 1)"))[Y[, "all0"] | Y[, "all1"]])
  list(b = b, V = V, n = nrow(d), docs = length(unique(d$id)), groups = length(unique(d$g)), params = sum(!is.na(b)),
       dropped = c(al, dropped_novar), flat = flat)
}
run <- function(label, sample_lab, d, model, ident) {
  specs <<- specs + 1
  if (model == "A") { r <- fit_within(d, "Ebase") } else {
    d$A_orig <- d$Abase * (d$amgen_role == "originator"); d$A_bios <- d$Abase * (d$amgen_role == "biosimilar"); d$E_nonAmgen <- d$Ebase * (d$maker != "Amgen")
    r <- fit_within(d, c("A_orig", "A_bios", "E_nonAmgen")) }
  thin <- ident < 500
  note <- sprintf("rows %d; doctors %d; absorbed doctor-year effects %d; other parameters estimated %d; dropped: %s; class-years with no outcome variation: %s; identifying doctors %d%s",
                  r$n, r$docs, r$groups, r$params, if (length(r$dropped)) paste(r$dropped, collapse = ", ") else "none", if (length(r$flat)) paste(r$flat, collapse = ", ") else "none", ident, if (thin) " (THIN: < 500)" else "")
  cat(label, "|", sample_lab, "|", note, "\n")
  terms <- if (model == "A") "Ebase" else c("A_orig", "A_bios", "E_nonAmgen")
  for (tm in terms) { e <- r$b[[tm]]; s <- sqrt(r$V[tm, tm])
    res[[length(res) + 1]] <<- data.frame(model = label, sample = sample_lab, term = tm, est = e, lo95 = e - Z * s, hi95 = e + Z * s, decision = NA, note = note, stringsAsFactors = FALSE) }
  if (model == "A") {
    e <- r$b[["Ebase"]]; s <- sqrt(r$V["Ebase", "Ebase"]); lo <- e - Z * s; hi <- e + Z * s
    dec <- if (thin) "INCONCLUSIVE (thin)" else if (hi < 0) "consistent with H1 within doctor" else if (lo > 0) "against H1" else "INCONCLUSIVE"
    res[[length(res) + 1]] <<- data.frame(model = label, sample = sample_lab, term = "decision", est = NA, lo95 = NA, hi95 = NA, decision = dec, note = note, stringsAsFactors = FALSE)
  } else {
    cvec <- c(A_orig = 1, A_bios = -1); e <- sum(cvec * r$b[names(cvec)]); s <- sqrt(as.numeric(t(cvec) %*% r$V[names(cvec), names(cvec)] %*% cvec)); lo <- e - Z * s; hi <- e + Z * s
    pts <- r$b[["A_orig"]] < 0 && r$b[["A_bios"]] > 0
    dec <- if (thin) "INCONCLUSIVE (thin)" else if (hi < 0 && pts) "sign flip consistent with the prediction" else if (lo > 0) "against the prediction" else "INCONCLUSIVE"
    res[[length(res) + 1]] <<- data.frame(model = label, sample = sample_lab, term = "contrast A_orig - A_bios", est = e, lo95 = lo, hi95 = hi, decision = dec, note = note, stringsAsFactors = FALSE)
  }
}
full <- P[P$amgen2024 == 0, ]; restr <- full[full$restricted == 1, ]; no24 <- P[P$year != 2024, ]
run("A within-doctor", "full (Amgen 2024 excluded)", full, "A", idc[["baseline-fixed E, all pairs (A(v))"]])
run("A within-doctor", "comparable maturity", restr, "A", idc[["baseline-fixed E, comparable maturity (new)"]])
run("F Amgen role reversal", "full (Amgen 2024 excluded)", full, "F", idc[["baseline-fixed Amgen exposure A, all pairs (new)"]])
run("F Amgen role reversal", "comparable maturity", restr, "F", idc[["baseline-fixed Amgen exposure A, comparable maturity (new)"]])
run("A within-doctor", "SENS: all 2024 rows dropped", no24, "A", idc[["baseline-fixed E, all pairs (A(v))"]])
run("F Amgen role reversal", "SENS: all 2024 rows dropped", no24, "F", idc[["baseline-fixed Amgen exposure A, all pairs (new)"]])
out <- do.call(rbind, res); write.csv(out, out_csv, row.names = FALSE)
print(out[, c("model", "sample", "term", "est", "lo95", "hi95", "decision")], row.names = FALSE); cat("specifications run:", specs, "(count 131 ->", 131 + specs, ")\n")
