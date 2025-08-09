# Variables
R = Rscript
REQS = requirements_r.txt
DATA_SCRIPT = ./IRT/data.R
FIT_SCRIPT = ./IRT/fit_2PL.R
PLOTS_SCRIPT = ./IRT/plots.R

RAW_DATA = data/raw/post_test.rds data/raw/pre_test.rds
CLEAN_DATA = data/clean/model_data.rds data/clean/stan_data.rds data/clean/class_subjects.rds
MODEL = IRT/models/irt_model.rds
PLOTS_DIR = plots

.PHONY: all install_r_packages preprocess fit_2pl plot clean

all: $(PLOTS_DIR)

install_r_packages:
	@echo "Installing R packages from $(REQS)..."
	$(R) -e "pkgs <- readLines('$(REQS)'); install.packages(setdiff(pkgs, rownames(installed.packages())), repos='https://cloud.r-project.org')"
	$(R) -e "if (!requireNamespace('cmdstanr', quietly = TRUE)) install.packages('cmdstanr', repos = c('https://stan-dev.r-universe.dev', getOption('repos')))"
	$(R) -e "if (!cmdstanr::cmdstan_version(error_on_NA = FALSE) > 0) tryCatch(cmdstanr::install_cmdstan(), error = function(e) { message('Error installing CmdStan. See https://mc-stan.org/cmdstanr/ for troubleshooting.'); stop(e) })"

$(CLEAN_DATA): $(RAW_DATA) $(DATA_SCRIPT) | install_r_packages
	@echo "Preprocessing data with data.R..."
	$(R) $(DATA_SCRIPT)

preprocess: $(CLEAN_DATA)

$(MODEL): $(CLEAN_DATA) $(FIT_SCRIPT) | install_r_packages
	@echo "Fitting 2PL model with fit_2PL.R..."
	$(R) $(FIT_SCRIPT)

fit_2pl: $(MODEL)

$(PLOTS_DIR): $(MODEL) $(PLOTS_SCRIPT) | install_r_packages
	@echo "Generating plots with plots.R..."
	@mkdir -p $(PLOTS_DIR)
	$(R) $(PLOTS_SCRIPT)

plot: $(PLOTS_DIR)

clean:
	rm -f data/clean/model_data.rds data/clean/stan_data.rds IRT/models/irt_model.rds
	rm -rf $(PLOTS_DIR)
