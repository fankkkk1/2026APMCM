$$
L_{ij}=\log(1+I_{ij}/I_*),\quad m_{ij}=\operatorname{med}_{r\in W_{31}(i)} L_{rj}.
$$

$$
a_i=\operatorname{med}_j(L_{ij}-m_{ij}),\qquad R_{ij}=L_{ij}-a_i.
$$

$$
a=\frac{t-t_i}{t_{i+1}-t_i},\qquad b=\frac{\lambda-\lambda_j}{\lambda_{j+1}-\lambda_j}.
$$

$$
S=(1-a)(1-b)J_{ij}+a(1-b)J_{i+1,j}+(1-a)bJ_{i,j+1}+abJ_{i+1,j+1}.
$$

$$
q(t)=Q_s\sum_r\beta_r B_r(t),\quad \beta_r\geq0,\qquad \widehat C(t)=C(0)+\int_0^tq(s)\,ds.
$$

$$
\frac{1}{|O|}\sum_{i\in O}\rho_{1.345}\!\left(\frac{\widehat C(t_i)-C_i}{s_C}\right)+\frac{\lambda}{2}\operatorname{mean}[(D_2\beta)^2].
$$

$$
\tilde g_g(t)=\max(0,s_g(t)),\qquad \tilde G_g(t)=\int_0^t\max(0,s_g(r))\,dr.
$$

$$
\frac{d\tilde G_g}{d\widehat C}=\frac{\tilde g_g(t)}{q(t)},\qquad q(t)>0.
$$

$$
\widehat t_{\mathrm{on}}=\frac{k_{\mathrm{on}}}{q_{\mathrm{early}}},\qquad k_{\mathrm{on}}\geq0.
$$

$$
C^a(t)=\max_{r\leq t}C(r),\qquad u(v)=(C^a)^{-1}\{C^a(v-\tau_0)-k\}.
$$

$$
z_{T,i}=(1-\alpha_T)z_{T,i-1}+\alpha_T\ell_i,\qquad \alpha_T=1-e^{-\Delta t/T}.
$$

$$
x_{b,i}=[z_{4,i},z_{20,i},z_{60,i},z_{20,i}-\max_{r\leq i}z_{20,r}].
$$

$$
x_5=[C/(1000\,\mathrm{m}^3),x_b],\qquad x_6=[x_b,C/(1000\,\mathrm{m}^3),q_{10}/(10\,\mathrm{m}^3/\mathrm{s})].
$$

$$
\omega_h(t)=\frac{\exp[-D_h(t)/2]}{\sum_{s\in\mathcal S}\exp[-D_s(t)/2]}.
$$

$$
M_g(t)=\sum_{h\in\mathcal S}\omega_h(t)m_{hg}(C^a(t)).
$$

$$
E_{V,hg}=\frac{|\int\hat g_{hg}(t)dt-\int g_{hg}(t)dt|}{\int g_{hg}(t)dt}.
$$

$$
R_g=\frac{1}{K}\sum_{h=1}^{K}\sqrt{\frac{1}{n_h^{\mathrm{test}}}\sum_{i=1}^{n_h^{\mathrm{test}}}(\hat g_{hgi}-g_{hgi})^2}.
$$

$$
e_{hg,w}(v)=\int_{v-w}^{v}[\hat g_{hg}(r)-g_{hg}(r)]\,dr,\quad R_{g,w}=\frac{1}{K}\sum_{h=1}^{K}\sqrt{\frac{1}{m_h}\sum_{v\in V_{h,w}}e_{hg,w}(v)^2}.
$$

$$
\hat g_g(t)=\frac{1}{2}\max(0,F_g(x_5(t)))+\frac{1}{2} M_g(t).
$$