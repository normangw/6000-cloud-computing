# Slide figures (display only; no new model). Palette: blue #0073ae (main), purple #682c94 (accent).
# Usage: Rscript scripts/48_slide_figures.R <extract_dir> <out_dir>
# 1. Boxplot of post-launch biosimilar share by 2019 payment group (unpaid / middle / top), groups exactly as in
#    scripts/43_estimate_frozen_specs.R section 4; doctors drawn as faint anonymous dots (no identifiers, no labels).
# 2. Forest plot of the existing yearly switching (discrete-time hazard) estimates from
#    outputs/tables/results_01_hazard_coefficients_20261127.csv (97.5% intervals, as stored). Nothing is re-estimated.
args <- commandArgs(TRUE); ex <- args[1]; od <- args[2]; dir.create(od, showWarnings = FALSE, recursive = TRUE)
BLUE <- "#0073ae"; PURPLE <- "#682c94"; INK <- "#191919"; GREY <- "#5b5f66"
DA <- read.csv(file.path(ex, "doctors_all.csv"), stringsAsFactors = FALSE)
groups3 <- function(cl, gp) {
  x <- DA[DA$drug_class == cl & DA$group == gp, ]; pay <- x$pay_orig_2019; q3 <- quantile(pay[pay > 0], 0.75)
  x$grp <- ifelse(pay == 0, "none", ifelse(pay >= q3, "top", "mid")); x$sh <- ifelse(x$post_tot > 0, x$post_bios / x$post_tot, NA)
  x <- x[!is.na(x$sh), ]; x$grp <- factor(x$grp, levels = c("none", "mid", "top"), labels = c("unpaid", "middle", "top")); x
}
panels <- list(list("rituximab", "oncology", "Rituximab, oncology"), list("bevacizumab", "oncology", "Bevacizumab, oncology\n(not tested)"),
               list("bevacizumab", "ophthalmology", "Bevacizumab, eye doctors"))
png(file.path(od, "box_share_by_payment_group.png"), width = 2400, height = 900, res = 200)
par(mfrow = c(1, 3), mar = c(3.2, 5.6, 4.2, 0.8), mgp = c(3.9, 0.8, 0), family = "sans", col.axis = INK, col.lab = INK, fg = GREY, cex = 1, cex.axis = 1.3, cex.lab = 1.3)
set.seed(1)
for (p in panels) {
  x <- groups3(p[[1]], p[[2]])
  boxplot(sh ~ grp, data = x, ylim = c(0, 1), outline = FALSE, col = "#e5f1f7", border = BLUE, lwd = 1.6, boxwex = 0.6,
          ylab = if (identical(p, panels[[1]])) "Post-launch biosimilar share" else "", xlab = "", main = p[[3]], cex.main = 1.35, font.main = 1, las = 1, yaxt = "n")
  axis(2, at = seq(0, 1, 0.25), las = 1)
  stripchart(sh ~ grp, data = x, vertical = TRUE, method = "jitter", jitter = 0.22, add = TRUE, pch = 16, cex = 0.45, col = adjustcolor(PURPLE, alpha.f = 0.28))
}
dev.off()

## Forest plot (existing estimates only)
H <- read.csv("outputs/tables/results_01_hazard_coefficients_20261127.csv", stringsAsFactors = FALSE)
H <- H[grepl("^oncology", H$stratum), ]
rows <- list(
  list("Main model (per 2.7-fold payment)", "MAIN (frozen, no state)", "E", "a"),
  list("  errors clustered by state", "SENS state-clustered SE", "E", "a"),
  list("  exposure: 3-year average 2017-2019", "EXPOSURE 3-year average 2017-2019", "E", "a"),
  list("  exposure: prior-year payments", "EXPOSURE yearly prior-year", "E", "a"),
  list("Main model, per SD among payees", "MAIN rescaled: E per SD among payees", "Ez", "b"),
  list("  placebo A: makers with no class product", "PLACEBO A per SD among payees (ln(1+$))", "Az", "b"),
  list("  placebo B: 15 largest non-class payers", "PLACEBO B per SD among payees (ln(1+$))", "Bz", "b"),
  list("Any payment vs none (0/1)", "EXPOSURE any payment (0/1)", "E", "c"))
get <- function(cl, mdl, term) { r <- H[H$class == cl & H$model == mdl & H$term == term, ]; stopifnot(nrow(r) == 1); c(r$OR, r$OR_lo, r$OR_hi) }
png(file.path(od, "forest_yearly_switching.png"), width = 2400, height = 1150, res = 200)
layout(matrix(1:3, 1), widths = c(1.45, 1, 1)); n <- length(rows); yy <- rev(seq_len(n)) + c(0, 0, 0, 0, -0.4, -0.4, -0.4, -0.8)
par(mar = c(4, 0.5, 3, 0.5)); plot.new(); plot.window(xlim = c(0, 1), ylim = c(min(yy) - 0.6, max(yy) + 0.6))
for (i in seq_len(n)) text(1, yy[i], rows[[i]][[1]], adj = 1, cex = 1.75, col = INK, font = if (substr(rows[[i]][[1]], 1, 1) == " ") 1 else 2)
for (cl in c("bevacizumab", "rituximab")) {
  par(mar = c(4.6, 1, 3.4, 1), cex.axis = 1.5, cex.lab = 1.35); v <- t(sapply(rows, function(r) get(cl, r[[2]], r[[3]])))
  plot(NA, xlim = c(0.25, 2.2), ylim = c(min(yy) - 0.6, max(yy) + 0.6), log = "x", yaxt = "n", xlab = "Odds ratio (97.5% interval, log scale)", ylab = "", main = paste(toupper(substr(cl, 1, 1)), substring(cl, 2), " oncology", sep = ""), font.main = 1, cex.main = 1.8, xaxt = "n")
  axis(1, at = c(0.25, 0.5, 1, 2), labels = c("0.25", "0.5", "1", "2"))
  abline(v = 1, col = GREY, lty = 2, lwd = 1.5)
  for (i in seq_len(n)) { col <- if (rows[[i]][[2]] == "MAIN (frozen, no state)") BLUE else if (grepl("PLACEBO", rows[[i]][[2]])) PURPLE else BLUE
    segments(max(v[i, 2], 0.25), yy[i], min(v[i, 3], 2.2), yy[i], col = col, lwd = 3); points(v[i, 1], yy[i], pch = if (grepl("PLACEBO", rows[[i]][[2]])) 18 else 16, col = col, cex = 1.8)
    if (v[i, 2] < 0.25) arrows(0.3, yy[i], 0.25, yy[i], length = 0.08, col = col, lwd = 2); if (v[i, 3] > 2.2) arrows(2.05, yy[i], 2.2, yy[i], length = 0.08, col = col, lwd = 2) }
}
dev.off(); cat("wrote", od, "\n")
