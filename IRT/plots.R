library(here)
library(ggplot2)
library(stringr)
library(tidybayes)
library(cmdstanr)
library(posterior)
library(bayesplot)
library(tidyverse)
library(patchwork)
library(forcats)
library(knitr)
library(kableExtra)
library(scales)

# Prepare for plotting ----------------------------------------------------

# AAAI compliant theme 

shared_theme <- theme_minimal() +
  theme(
    text             = element_text(family = "Times New Roman", size = 12),
    axis.title       = element_text(size = 12),
    axis.text        = element_text(size = 12),
    axis.text.x      = element_text(size = 10),
    legend.title     = element_blank(),
    legend.text      = element_text(size = 12),
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    # add back the axes
    axis.line.x      = element_line(color = "black"),
    axis.line.y      = element_line(color = "black"),
    panel.border     = element_blank(),
  )

# Read Data ---------------------------------------------------------------

# Read in model from irt_final.R 
fit_cm <- read_rds(here("IRT","models","irt_model.rds"))

# Extract draws from the fitted model
draws_prior <- fit_cm$draws(format="draws_df")

exams_long<- read_rds(here("data","clean","model_data.rds"))

# For adhoc reporting of class names
class_subjects<-read_rds(here("data","clean","class_subjects.rds"))

# Build maps from items / students to exam creation processes

item2proc <- exams_long %>%
  distinct(question_id_factor, process) %>%
  filter(process != "pretest")      # drop pretest for item plots

student2proc <- exams_long %>%
  distinct(student_id_factor, process)

# Extract and tidy up draws on a and b

a_draws <- draws_prior %>%
  select(starts_with("a[")) %>%
  pivot_longer(everything(),
               names_to  = "param",
               values_to = "value") %>%
  mutate(j = as.integer(str_extract(param, "(?<=\\[)\\d+"))) 

a_draws_agg <- a_draws %>%
  inner_join(item2proc, by = c("j" = "question_id_factor")) %>%
  group_by(param, process) %>%
  summarize(value = mean(value)) %>%
  mutate(process = recode(process,
                          gan   = "AI Generated",
                          stats = "Standardized Tests"))

# difficulty b[j]
b_draws <- draws_prior %>%
  select(starts_with("b[")) %>%
  pivot_longer(everything(),
               names_to  = "param",
               values_to = "value") %>%
  mutate(j = as.integer(str_extract(param, "(?<=\\[)\\d+")))

b_draws_agg <- b_draws %>%
  inner_join(item2proc, by = c("j" = "question_id_factor")) %>%
  group_by(param, process) %>%
  summarize(value = mean(value)) %>%
  mutate(process = recode(process,
                          gan   = "AI Generated",
                          stats = "Standardized Tests"))

means_a <- a_draws_agg %>%
  group_by(process) %>%
  summarize(mean_value = mean(value), .groups = "drop")

means_b <- b_draws_agg %>%
  group_by(process) %>%
  summarize(mean_value = mean(value), .groups = "drop")

# Difficulty and Discrimination Plots -------------------------------------

# Discrimination plot with its legend inside
p_a <- ggplot(a_draws_agg, aes(x = value, fill = process, color = process)) +
  geom_density(alpha = 0.3, linewidth = 0.5) +
  geom_vline(data = means_a,
             aes(xintercept = mean_value, color = process),
             linetype = "dashed", linewidth = 0.7) +
  scale_fill_discrete(labels = c("AI Generated", "Standardized Tests")) +
  scale_color_discrete(labels = c("AI Generated", "Standardized Tests")) +
  labs(x = expression(hat(alpha)), y = "Density") +
  shared_theme +
  theme(
    legend.position.inside   = c(0.8, 0.8),
    legend.direction  = "vertical",
    legend.background = element_rect(fill = alpha("white", 0.5))
  ) +
  scale_x_continuous(expand = c(0, 0)) +
  scale_y_continuous(expand = c(0, 0))

# Difficulty plot with its legend inside
p_b <- ggplot(b_draws_agg, aes(x = value, fill = process, color = process)) +
  geom_density(alpha = 0.3, linewidth = 0.5) +
  geom_vline(data = means_b,
             aes(xintercept = mean_value, color = process),
             linetype = "dashed", linewidth = 0.7) +
  scale_fill_discrete(labels = c("AI Generated", "Standardized Tests")) +
  scale_color_discrete(labels = c("AI Generated", "Standardized Tests")) +
  labs(x = expression(hat(beta)), y = "Density") +
  shared_theme +
  theme(
    legend.position.inside   = c(0.8, 0.8),
    legend.direction  = "vertical",
    legend.background = element_rect(fill = alpha("white", 0.5))
  )+
  scale_x_continuous(expand = c(0, 0)) +
  scale_y_continuous(expand = c(0, 0)) 
# 
# p_c <- ggplot(c_draws_agg, aes(x = value, fill = process, color = process)) +
#   geom_density(alpha = 0.3, size = 0.5) +
#   geom_vline(data = means_c,
#              aes(xintercept = mean_value, color = process),
#              linetype = "dashed", size = 0.7) +
#   scale_fill_discrete(labels = c("AI Generated", "Standardized Tests")) +
#   scale_color_discrete(labels = c("AI Generated", "Standardized Tests")) +
#   labs(x = expression(hat(gamma)), y = "Density") +
#   shared_theme +
#   theme(
#     legend.position   = c(0.8, 0.8),
#     legend.direction  = "vertical",
#     legend.background = element_rect(fill = alpha("white", 0.5))
#   )+
#   scale_x_continuous(expand = c(0, 0)) +
#   scale_y_continuous(expand = c(0, 0)) 


# For p_a (Discrimination)
ggsave(here('plots' ,'discrimination.png'),
       plot   = p_a,
       width  = 5,     # inches
       height = 4,     # inches
       units  = "in",
       dpi    = 300)

# For p_b (Difficulty)
ggsave(here('plots' ,'difficulty.png'),
       plot   = p_b,
       width  = 5,
       height = 4,
       units  = "in",
       dpi    = 300)

# Ability Plot ------------------------------------------------------------
theta_draws <- draws_prior %>%
  select(starts_with("theta[")) %>%
  pivot_longer(
    everything(),
    names_to  = "param",
    values_to = "value"
  ) %>%
  mutate(i = as.integer(str_extract(param, "(?<=\\[)\\d+"))) %>%
  inner_join(
    student2proc, 
    by = c("i" = "student_id_factor"),
    relationship = "many-to-many"
  ) %>%
  mutate(process = recode(process,
                          gan   = "AI Generated",
                          stats = "Standardized Tests")) %>%
  filter(process != "pretest")

# Compute mean θ per process for vertical lines
means_theta <- theta_draws %>%
  group_by(process) %>%
  summarize(mean_value = mean(value), .groups = "drop") %>%
  filter(process != "pretest")

# Plot posterior mean ability by process
p_theta <- ggplot(theta_draws, aes(x = value, fill = process, color = process)) +
  geom_density(alpha = 0.3, linewidth = 0.5) +
  geom_vline(data = means_theta,
             aes(xintercept = mean_value, color = process),
             linetype = "dashed", linewidth = 0.7) +
  scale_fill_discrete(labels = c("AI Generated", "Standardized Tests")) +
  scale_color_discrete(labels = c("AI Generated", "Standardized Tests")) +
  labs(x = expression(hat(theta)), y = "Density") +
  shared_theme +
  theme(
    legend.position.inside   = c(0.8, 0.8),
    legend.direction  = "vertical",
    legend.background = element_rect(fill = alpha("white", 0.5))
  ) +
  scale_x_continuous(expand = c(0, 0)) +
  scale_y_continuous(expand = c(0, 0))

# Save the θ plot
ggsave(here('plots','ability.png'),
       plot   = p_theta,
       width  = 5,
       height = 4,
       units  = "in",
       dpi    = 300)

# Posterior Predictive Checks ---------------------------------------------

# 2. Extract posterior draws of p; this gives a draws_array [iterations × chains × n_obs]
draws_array <- fit_cm$draws("p")  

# Convert to a data frame of draws; columns will be p[1], p[2], …, p[n_obs]
draws_df <- as_draws_df(draws_array)

# Pivot into long form
posterior_long <- draws_df %>%
  mutate(draw = row_number()) %>%       # label each draw
  pivot_longer(
    cols = starts_with("p["),
    names_to = "obs",
    names_pattern = "p\\[(\\d+)\\]",
    values_to = "p"
  ) %>%
  mutate(obs = as.integer(obs))

# Map observations to process types
process_map <- exams_long %>% 
  mutate(obs = row_number()) %>%
  select(process, obs)

# Attach process_type for each observation
posterior_long <- posterior_long %>%
  left_join(
    process_map,
    by = "obs"
  )

# Compute mean p per process_type *within each draw*
posterior_by_proc <- posterior_long %>%
  group_by(draw, process) %>%
  summarize(mean_p = mean(p), .groups = "drop")  %>%
  mutate(process = recode_factor(process,
                                 gan     = "AI Generated",
                                 stats   = "Standardized Tests",
                                 pretest = "Pre-test"),
         process = factor(process,
                          levels = c("AI Generated",
                                     "Standardized Tests",
                                     "Pre-test")))
#  Compute observed proportion correct per process_type
obs_proc <- exams_long %>%
  group_by(process) %>%
  summarise(observed = mean(correct))  %>%
  mutate(process = recode_factor(process,
                                 gan     = "AI Generated",
                                 stats   = "Standardized Tests",
                                 pretest = "Pre-test"),
         process = factor(process,
                          levels = c("AI Generated",
                                     "Standardized Tests",
                                     "Pre-test")))


default_hues <- hue_pal()(3)  # ← correctly calls the function returned by hue_pal

# Align colors with other plots
custom_colors <- c(
  "AI Generated"        = rgb(253, 116, 112, maxColorValue = 255),  # red
  "Standardized Tests"  = rgb(0, 191, 195, maxColorValue = 255),    # blue
  "Pre-test"            = default_hues[2]                           # keep green as is
)

# Plot the posterior predictive checks
ppcs <- ggplot(posterior_by_proc, aes(x = mean_p, fill = process, color = process)) +
  geom_density(alpha = 0.3, size = .5) +
  geom_vline(
    data = obs_proc,
    aes(xintercept = observed, linetype = "Observed proportion correct"),
    color       = "black",
    size        = 0.8,
    show.legend = FALSE
  ) +
  facet_wrap(~ process, ncol = 3, scales = "free_x") +
  scale_x_continuous(breaks = pretty_breaks(n = 3),
                     expand = c(0, 0)) +
  scale_fill_manual(
    name   = "Process Type",
    values = custom_colors,
    guide  = guide_legend(override.aes = list(linetype = 0))
  ) +
  scale_color_manual(
    name   = "Process Type",
    values = custom_colors
  ) +
  scale_linetype_manual(
    name   = NULL,
    values = "dashed",
    labels = "Observed proportion correct",
    guide  = guide_legend(override.aes = list(color = "black"))
  ) +
  labs(x = "Mean Predicted Probability", y = "Density") +
  shared_theme +
  theme(
    strip.text        = element_blank(),
    legend.position   = "bottom",
    legend.direction  = "horizontal",
    legend.background = element_rect(fill = alpha("white", 0.5)),
    panel.border      = element_rect(color = "black", fill = NA, linewidth = 0.5)
  ) +
  scale_y_continuous(expand = c(0, 0)) 

ggsave(here('plots', 'posterior_predictive_checks.png'),
       plot = ppcs,
       width  = 5,     # inches
       height = 4,      # inches
       units  = "in",
       dpi    = 300)

# Test information curves -------------------------------------------------

## Test Info Curves Plot ------------

summ <- fit_cm$summary(c("a","b")) %>%
  as_tibble(rownames = "param") %>%
  select(variable, mean)

# split into 'a' vs 'b' and item index
item_params <- summ %>%
  tidyr::extract(variable, into = c("par","item"), regex = "([ab])\\[(\\d+)\\]") %>%
  mutate(
    item = as.integer(item),
    par  = if_else(par=="a", "a_est", "b_est")
  ) %>%
  pivot_wider(names_from = par, values_from = mean)

# --- 3. Join with item x process lookup ---

item_meta <- exams_long %>%
  distinct(item=question_id_factor, class=class_id, process) %>%
  mutate(
    process = recode(process,
                     gan     = "AI",
                     stats   = "Standardized Test",
                     pretest = "Pretest")
  )

# AI items
ai_items <- item_params %>%
  left_join(item_meta, by = "item") %>%
  filter(process == "AI")

#AP Stats items 
stats_items <- item_params %>%
  left_join(item_meta, by = "item") %>%
  filter(process == "Standardized Test")

# --- 4. Compute the Test Information Curve over θ ---

theta_grid <- seq(-3, 3, length.out = 201)
ai_classes    <- unique(ai_items$class)

ai_tic_df <- expand_grid(
  theta = theta_grid,
  class = ai_classes
) %>%
  rowwise() %>%
  mutate(
    # restrict to items in this class
    info = {
      cls_idx <- which(ai_items$class == class)
      a_j      <- ai_items$a_est[cls_idx]
      b_j      <- ai_items$b_est[cls_idx]
      P_ij     <- plogis(a_j * (theta - b_j))
      sum(a_j^2 * P_ij * (1 - P_ij))
    }
  ) %>%
  ungroup()

ai_tic_df_avg <- ai_tic_df %>% 
  group_by(class) %>%
  summarise(
    max_info = max(info)
  )

stats_classes    <- unique(stats_items$class)

stats_tic_df <- expand_grid(
  theta = theta_grid,
  class = stats_classes
) %>%
  rowwise() %>%
  mutate(
    info = {
      cls_idx <- which(stats_items$class == class)
      a_j      <- stats_items$a_est[cls_idx]
      b_j      <- stats_items$b_est[cls_idx]
      P_ij     <- plogis(a_j * (theta - b_j))
      sum(a_j^2 * P_ij * (1 - P_ij))
    }
  ) %>%
  ungroup()

stats_tic_df_avg <- stats_tic_df %>% 
  group_by(class) %>%
  summarise(
    max_info = max(info)
  )

combined <- bind_rows(ai_tic_df, stats_tic_df) %>%
  mutate(
    process = ifelse(class %in% ai_classes, "AI", "Standardized Test")
  ) %>% 
  left_join(class_subjects, by = c("class"="class_id"))

tics <- ggplot(combined, aes(x = theta, y = info, color = factor(ind), group = factor(class))) +
  geom_line(size = .5) +
  labs(
    x = expression(theta~"(ability)"),
    y = expression("I"(theta)),
    color = "Course Subject"
  ) +
  facet_wrap(~ process, ncol = 2) +
  theme_minimal() +
  shared_theme +
  theme(
    plot.title       = element_text(hjust = 0.5, size = 14, face = "bold"),
    axis.title       = element_text(size = 12),
    legend.title     = element_text(size = 12),
    legend.text      = element_text(size = 12),
    strip.text       = element_text(size = 12),
    strip.background = element_rect(fill = NA, color = NA),
    # legend inside plot
    legend.position.inside  = c(.5, 0.75),
    legend.background = element_rect(fill = alpha("white", 0.7), color = "black")
  ) +
  scale_x_continuous(expand = c(0, 0.05)) +
  scale_y_continuous(expand = c(0, 0.2)) 

ggsave(here('plots' ,'tics.png'),
       plot   = tics,
       width  = 10,     # inches
       height = 4,     # inches
       units  = "in",
       dpi    = 300)


# Adhoc stats -------------------------------------------------------------

# 1. Define breaks & labels exactly as in Baker (2001)
bin_breaks <- c(0,
                0.01, 0.35,
                0.65, 1.35,
                1.70, Inf)

bin_labels <- c("none",
                "Very low",
                "Low",
                "Moderate",
                "High",
                "Very high")

# 2. Re‑cut
a_summary <- a_draws_agg %>%
  mutate(bin = cut(value,
                   breaks = bin_breaks,
                   labels = bin_labels,
                   right  = FALSE)) %>%
  group_by(process, bin) %>%
  summarise(n = n(), .groups = "drop_last") %>%
  mutate(prop = n / sum(n)) %>%
  ungroup()

# 1. Prepare your table
table_df <- a_summary %>%
  select(process, bin, prop) %>%           # drop n
  mutate(percent = round(prop * 100, 1)) %>%         # convert to %
  select(-prop) %>%
  pivot_wider(                             # wide format: one column per process
    names_from  = process,
    values_from = percent
  ) %>%
  # if any combinations were missing, fill with 0
  replace_na(list(
    `AI Generated`        = 0,
    `Standardized Tests`  = 0
  )) %>%
  # ensure the bins appear in your desired order
  mutate(bin = factor(bin, levels = c(
    "none", "Very low", "Low", "Moderate", "High", "Very high"
  ))) %>%
  arrange(bin)

# 2. Print as LaTeX
kable(
  table_df,
  format    = "latex",
  booktabs  = TRUE,
  col.names = c("Bin",
                "AI Generated (\\%)",
                "Standardized Tests (\\%)"),
  align     = c("l","r","r")
)


# Bayesian Mean Differences  ----------------------------------------------

# Alpha 

a_draws_diff <- draws_prior %>%
  # 1) tag each posterior draw with its row number
  mutate(draw = row_number()) %>%
  # 2) pull out only the b[...] columns (and our new draw index)
  select(draw, starts_with("a[")) %>%
  # 3) pivot into long form, preserving draw
  pivot_longer(
    cols      = -draw,
    names_to  = "param",
    values_to = "value"
  ) %>%
  # 4) extract the item index j from the param name
  mutate(
    item = as.integer(str_extract(param, "(?<=\\[)\\d+(?=\\])"))
  ) %>%
  select(draw, item, value)

# now join on item2proc to get process labels:
alpha_by_draw <- a_draws_diff %>%
  left_join(item2proc, by = c("item" = "question_id_factor"))

# and you can repeat the group‐means + δ calculation as before:
delta_draws_a <- alpha_by_draw %>%
  group_by(draw, process) %>%
  summarize(mean_beta = mean(value), .groups="drop") %>%
  pivot_wider(names_from = process, values_from = mean_beta) %>%
  mutate(delta = gan - stats)

delta_summary_a <- delta_draws_a %>%
  summarize(
    post_mean    = mean(delta),
    CI_lower     = quantile(delta, 0.025),
    CI_upper     = quantile(delta, 0.975),
    prob_delta_gt0 = mean(delta > 0)
  )

b_draws_diff <- draws_prior %>%
  # 1) tag each posterior draw with its row number
  mutate(draw = row_number()) %>%
  # 2) pull out only the b[...] columns (and our new draw index)
  select(draw, starts_with("b[")) %>%
  # 3) pivot into long form, preserving draw
  pivot_longer(
    cols      = -draw,
    names_to  = "param",
    values_to = "value"
  ) %>%
  # 4) extract the item index j from the param name
  mutate(
    item = as.integer(str_extract(param, "(?<=\\[)\\d+(?=\\])"))
  ) %>%
  select(draw, item, value)

# now join on item2proc to get process labels:
beta_by_draw <- b_draws_diff %>%
  left_join(item2proc, by = c("item" = "question_id_factor"))

# and you can repeat the group‐means + δ calculation as before:
delta_draws <- beta_by_draw %>%
  group_by(draw, process) %>%
  summarize(mean_beta = mean(value), .groups="drop") %>%
  pivot_wider(names_from = process, values_from = mean_beta) %>%
  mutate(delta = gan - stats)

delta_summary_b<- delta_draws %>%
  summarize(
    post_mean    = mean(delta),
    CI_lower     = quantile(delta, 0.025),
    CI_upper     = quantile(delta, 0.975),
    prob_delta_gt0 = mean(delta > 0)
  )


# Average max info --------------------------------------------------------

avg_max <- combined %>%
  group_by(class) %>%
  filter(info ==max(info)) %>% 
  group_by(process) %>%
  summarise(
    avg_max = mean(info),
    avg__theta = mean(theta),
    .groups = "drop"
  )


# I at 0 ------------------------------------------------------------------

# Compute information at theta = 0

at_zero <- combined %>% 
  group_by(process, theta) %>%
  summarize(
    mean = mean(info)
  ) %>%
  filter(theta == 0)


# Ranges ------------------------------------------------------------------

ranges<-combined %>% 
  group_by(process, theta) %>%
  summarize(
    mean = mean(info)
  ) %>% pivot_wider(
    names_from  = process,
    values_from = mean
  ) %>% 
  mutate(
    greater = case_when(
      AI >= `Standardized Test` ~ "AI",
      TRUE  ~ "Standardized Test"
    )
  ) %>%
  group_by(greater) %>%
  summarize(
    min_theta = min(theta),
    max_theta = max(theta)
  )


# Rhat checks -------------------------------------------------------------
summ <- fit_cm$summary()


rhats<- tibble(rhat = summ$rhat)

ggplot(data = rhats, aes(x = rhat)) +
  geom_histogram(bins = 30, fill = "lightblue", color = "black") +
  labs(x = "Rhat", y = "Count") +
  shared_theme +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1)
  )

ggsave(here('plots', 'rhat_histogram.png'),
       width  = 5,     # inches
       height = 4,     # inches
       units  = "in",
       dpi    = 300)


# ESS checks --------------------------------------------------------------

min_bulk <- min(summ$ess_bulk, na.rm = TRUE)
min_tail <- min(summ$ess_tail, na.rm = TRUE)

# Pretty Print for Reproducibility Package --------------------------------

# Convergence Checks

cat("\n\nConvergence Information:\n ")
cat("Max Rhat =", max_rhat, "\n")
cat("Minimum bulk ESS:", min_bulk, "\n")
cat("Minimum tail ESS:", min_tail, "\n")

cat("Difficulty: \n")
cat("Mean difficulty by process:\n")
means_b %>%
  rename(
    `Exam Type`=process,
    mean = mean_value
  )
  
cat("\nDifference in difficulties:\n")
delta_summary_b %>%
  rename(
    `Posterior Mean` = post_mean,
    `2.5%` = CI_lower,
    `97.5%` = CI_upper,
    `P(delta > 0)` = prob_delta_gt0
  )

cat("\nDiscrimination: \n")

means_a %>%
  rename(
    `Exam Type`=process,
    mean = mean_value
  )

cat("\nDifference in discrimination:\n")
delta_summary_a %>%
  rename(
    `Posterior Mean` = post_mean,
    `2.5%` = CI_lower,
    `97.5%` = CI_upper,
    `P(delta > 0)` = prob_delta_gt0
  )

cat("\nDiscrimination by Baker Label: \n")

table_df %>%
  rename(`Label` = bin)

cat("\nMax Information\n")
avg_max %>%
  mutate(
    Reliability = round(avg_max / (avg_max + 1), 2) # Reliability = I / (I + 1)
  ) %>%
  select(
    `Exam Type` = process,
    `Average Max Information` = avg_max,
    `Reliability` = Reliability,
    `Average Theta at Max Info` = avg__theta
  ) 

cat("\nInfo at Theta = 0\n")

at_zero %>%
  rename(
    `Exam Type` = process,
    `Information at Theta = 0` = mean
  )

cat("\n Ranges where AI > Std and vice versa:\n")

ranges %>%
  rename(
    `Greater Process` = greater,
    `Min Theta` = min_theta,
    `Max Theta` = max_theta
  )




