# 05. K-Means Algorithm Explanation & Mathematical Formulation

RetailIQ uses **K-Means Clustering** as its primary and sole machine learning algorithm for unsupervised customer segmentation.

## 5.1 RFM Feature Engineering
For each unique customer $i$ with at least one completed (or partially retained) revenue-generating order:
- **Recency ($R_i$):** Days elapsed between the deterministic reference date $T_{\text{ref}} = \max(\text{order\_date}) + 1\text{ day}$ and customer $i$'s most recent completed purchase date.
- **Frequency ($F_i$):** Count of unique completed `order_id` values placed by customer $i$.
- **Monetary ($M_i$):** Sum of net realized INR revenue (`net_revenue`, post-discount and post-return) across customer $i$'s completed orders.

Each raw feature vector is $\mathbf{x}_i = (R_i, F_i, M_i) \in \mathbb{R}^3$.

## 5.2 Outlier Handling & Feature Scaling (`StandardScaler`)
Because monetary spending spans thousands of INR while order frequency ranges from single digits to tens, unscaled Euclidean distance would be dominated entirely by `Monetary`. Before clustering:
1. Optional outlier capping is applied (default: **IQR Winsorization** at $[Q_1 - 1.5 \cdot \text{IQR},\; Q_3 + 1.5 \cdot \text{IQR}]$, with alternatives `log1p_iqr`, `clip_p99`, or `none`).
2. Each feature is standardized to zero mean and unit variance:
   $$z_{i,j} = \frac{x_{i,j} - \mu_j}{\sigma_j}, \quad j \in \{R, F, M\}$$

## 5.3 Centroid Initialization (`k-means++`)
Uniform random initialization risks poor local minima. `k-means++` selects the first centroid uniformly at random and picks each subsequent centroid $\mu_k$ with probability proportional to its squared distance to the closest existing centroid:
$$P(\mathbf{z}) = \frac{D(\mathbf{z})^2}{\sum_{\mathbf{z}'} D(\mathbf{z}')^2}$$
RetailIQ executes `n_init` independent restarts (default `20`) with a reproducible `random_state` (default `42`) and retains the solution with minimum inertia.

## 5.4 Iterative Lloyd's Optimization
Given $K$ clusters, iterate until convergence:
1. **Cluster Assignment (Squared Euclidean Distance):**
   $$c_i^{(t)} = \arg\min_{k \in \{1,\dots,K\}} \left\| \mathbf{z}_i - \boldsymbol{\mu}_k^{(t-1)} \right\|_2^2 = \arg\min_k \sum_{j \in \{R,F,M\}} \left(z_{i,j} - \mu_{k,j}^{(t-1)}\right)^2$$
2. **Centroid Recalculation:**
   $$\boldsymbol{\mu}_k^{(t)} = \frac{1}{|C_k^{(t)}|} \sum_{\mathbf{z}_i \in C_k^{(t)}} \mathbf{z}_i$$
3. **Objective Function (Within-Cluster Sum of Squares / Inertia):**
   $$J = \sum_{k=1}^{K} \sum_{\mathbf{z}_i \in C_k} \left\| \mathbf{z}_i - \boldsymbol{\mu}_k \right\|_2^2$$
4. **Convergence Criterion:** Iteration terminates when assignments stabilize or centroid movement satisfies $\|\boldsymbol{\mu}_k^{(t)} - \boldsymbol{\mu}_k^{(t-1)}\|_2 < \epsilon$ (default $\epsilon = 10^{-4}$), or `max_iter` (default `300`) is reached.

## 5.5 Optimal $K$ Selection
RetailIQ evaluates every candidate $K \in \{2,\dots,K_{\max}\}$ using:
- **Elbow Method (WCSS Knee):** Computes the maximum perpendicular distance from each $(K, J_K)$ point to the chord connecting $(K_{\min}, J_{K_{\min}})$ and $(K_{\max}, J_{K_{\max}})$.
- **Silhouette Score:** For each sample $i$, measures intra-cluster cohesion $a(i)$ vs nearest-cluster separation $b(i)$:
  $$s(i) = \frac{b(i) - a(i)}{\max(a(i),\, b(i))} \in [-1, +1]$$
  Higher Silhouette indicates tighter, better-separated clusters. RetailIQ recommends the highest Silhouette among $K \ge 3$ for actionable business granularity, while allowing analysts to override $K$ manually.
- **Complementary Indices:** Calinski-Harabasz (variance ratio, higher better) and Davies-Bouldin (average cluster similarity, lower better).

## 5.6 Time & Space Complexity
- Time per run: $O(T \cdot K \cdot N \cdot d)$ where $T$ = iterations, $K$ = clusters, $N$ = unique customers, $d = 3$ RFM dimensions. With $N \approx 2,400$ and $K = 5\text{–}6$, training finishes in under one second on commodity CPUs.
- Space: $O((N + K) \cdot d)$.
