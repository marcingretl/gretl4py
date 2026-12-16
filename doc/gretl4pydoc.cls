\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{gretl4pydoc}
% Use native Unicode/OpenType fonts; Pagella is an optional alternative.
\newif\ifgretlpagella
\DeclareOption{pagella}{\gretlpagellatrue}
\DeclareOption*{
	\PassOptionsToClass{\CurrentOption}{report}}
\ProcessOptions
\LoadClass[a4paper,11pt,twoside]{report}
\RequirePackage{iftex}
\RequireLuaTeX
\RequirePackage{xcolor}
\RequirePackage{graphicx}

\RequirePackage{dirtree,xargs,xspace,url,pifont,makeidx,ifthen,caption,subcaption,fancyvrb,tikz,pdflscape,catchfile,amsmath,xstring}
\RequirePackage[toc,title]{appendix}
\RequirePackage[final]{listings}
\RequirePackage{gretlwp}

% Font selection is centralized here rather than in gretlwp.sty.
\RequirePackage{fontspec}
\RequirePackage{unicode-math}
\ifgretlpagella
    \setmainfont{TeX Gyre Pagella}
    \setsansfont{TeX Gyre Heros}[Scale=MatchLowercase]
    \setmathfont{TeX Gyre Pagella Math}
\else
    \setmainfont{Libertinus Serif}
    \setsansfont{Libertinus Sans}[Scale=MatchLowercase]
    \setmathfont{Libertinus Math}
\fi
% Latin Modern Mono has a separate bold family: select it explicitly.
\setmonofont{lmmono10-regular.otf}[
    ItalicFont=lmmono10-italic.otf,
    BoldFont=lmmonolt10-bold.otf,
    BoldItalicFont=lmmonolt10-boldoblique.otf,
    SlantedFont=lmmonoslant10-regular.otf,
    BoldSlantedFont=lmmonolt10-boldoblique.otf,
    Scale=0.95,
    Ligatures=NoCommon
]
% The availability tables use a check mark in text mode. Libertinus does
% not provide U+2713, so use a dedicated OpenType symbol glyph.
\newfontface\gretlcheckfont{STIXTwoMath-Regular.otf}
\AtBeginDocument{\def\checkmark{\mbox{\gretlcheckfont\symbol{"2713}}}}
\RequirePackage{microtype}

\RequirePackage{xurl}
\usepackage[colorlinks,pdfusetitle]{hyperref}
\hypersetup{citecolor=magenta}
\usepackage[authoryear]{natbib}
%\usetikzlibrary{positioning, arrows.meta, matrix}
\usetikzlibrary{arrows.meta,positioning,fit,backgrounds,calc}

\newcommand{\proglang}[1]{\texttt{#1}}
\newcommand{\pkg}[1]{\textbf{#1}}
% \newcommand{\code}{\bgroup\@makeother\_\@makeother\~\@makeother\$\@codex}
\newcommand{\E}{\mathsf{E}}
\newcommand{\VAR}{\mathsf{VAR}}
\newcommand{\COV}{\mathsf{COV}}
\newcommand{\Prob}{\mathsf{P}}
\newcommand{\Code}[1]{\texttt{#1}}

\newenvironment{CodeChunk}{}{}

% \DefineVerbatimEnvironment{Code}{Verbatim}{}
\DefineVerbatimEnvironment{CodeInput}{Verbatim}{fontshape=sl,fontsize=\small}
\DefineVerbatimEnvironment{CodeOutput}{Verbatim}{}

\author{Marcin Błażejowski\\
	{\small \url{marcin@gretlconference.org}}\\
	Allin Cottrell\\
	{\small \url{cottrell@wfu.edu}}\\
	{\centering and}\\
	\pkg{gretl} developers (dream) Team}
\title{\pkg{gretl4py}: a package for calling \pkg{libgretl} from \proglang{Python}}
\prognum{6}

\date{\today}

\lstloadlanguages{[11]C++, [3]Python}

% C++ style
\lstdefinestyle{cppstyle}{
	language=[11]C++,
	basicstyle=\ttfamily\small,	  % Use a monospaced font 
	keywordstyle=\color{blue},    % Keywords in blue 
	commentstyle=\color{grey},    % Comments in green 
	stringstyle=\color{red},      % Strings in red 
	numbers=left,                 % Line numbers on the left 
	numberstyle=\tiny\color{gray}, % Style for line numbers 
	stepnumber=1,                 % Number every line 
	numbersep=5pt,                % Distance between line numbers and code 
	frame=L,
	backgroundcolor=\color{white}, % Background color 
	showstringspaces=false,       % Don't show spaces in strings 
	tabsize=2                     % Tab size
}

% All Python styles share one lexical definition. Do not rewrite source code:
% qualified names are highlighted as keywords, not via literate substitutions.
\lstdefinestyle{pythonstyle}{
	language=Python,
	basicstyle=\ttfamily\small,
	% Reset the global Hansl literate substitutions for Python.
	literate={},
	alsoletter={.},
	morekeywords={self,True,False,None},
	keywordstyle=\color{blue},
	keywords=[2]{
		int, float, complex, bool, str, bytes, list, tuple, set, dict,
		object, Sequence, Self, Figure,
		gretl.Bundle,
		gretl.Dataset,
		gretl.Matrix,
		gretl.Model,
		gretl.Model_NME,
		gretl.Model_NSE,
		gretl.Model_NSE_nl,
		gretl.Model_ar,
		gretl.Model_ar1,
		gretl.Model_arima,
		gretl.Model_biprobit,
		gretl.Model_dpanel,
		gretl.Model_duration,
		gretl.Model_garch,
		gretl.Model_gmm,
		gretl.Model_heckit,
		gretl.Model_hsk,
		gretl.Model_intreg,
		gretl.Model_lad,
		gretl.Model_logistic,
		gretl.Model_logit,
		gretl.Model_midasreg,
		gretl.Model_mle,
		gretl.Model_mpols,
		gretl.Model_negbin,
		gretl.Model_nls,
		gretl.Model_ols,
		gretl.Model_panel,
		gretl.Model_poisson,
		gretl.Model_probit,
		gretl.Model_quantreg,
		gretl.Model_tobit,
		gretl.Model_tsls,
		gretl.Model_var,
		gretl.Model_vecm,
		gretl.Model_wls,
		gretl.Package,
		matplotlib.figure.Figure,
		numpy.array,
		numpy.complex128,
		numpy.ndarray,
		os.PathLike,
		pandas.DataFrame,
		pandas.core.frame.DataFrame,
		pandas.core.series.Series
	},
	keywordstyle=[2]\color{pythtype},
	%emph={MyClass,__init__},      % Custom highlighting
	emphstyle=\color{red},     % Custom highlighting style
	stringstyle=\color{pythgreen},
	frame=tb,                      % Any extra options here
	showstringspaces=false,
	showspaces=false,
	keepspaces=true,
	breaklines=true
}

% Font variants inherit the same lexical rules and colors.
\lstdefinestyle{pythonstylebold}{
	style=pythonstyle,
	basicstyle=\ttfamily\bfseries\small
}

\lstdefinestyle{pythonstylefoot}{
	style=pythonstyle,
	basicstyle=\ttfamily\footnotesize
}

%% Hansl syntax highlight
\lstdefinelanguage{Hansl}{
	morekeywords={add, adf, anova, append, ar, ar1, arbond, arch, arima, bds, biprobit, boxplot, break,
		catch, chow, clear, coeffsum, coint, coint2, corr, corrgm, cusum, data, dataset, debug,
		delete, diff, difftest, discrete, dpanel, dummify, duration,  elif, else, end, endif, endloop,
		eqnprint, equation, estimate, fcast, foreign, fractint, freq, function, garch, genr, gmm, gnuplot,
		graphpg, hausman, heckit, help, hsk, hurst, if, include, info, intreg, join, kalman, kpss, labels,
		lad, lags, ldiff, leverage, levinlin, logistic, logit, logs, loop, mahal, makepkg, markers,
		meantest, mle, modeltab, modprint, modtest, mpols, negbin, nls, normtest, nulldata, ols, kdplot,
		omit, open, orthdev, outfile, panel, pca, pergm, poisson, print, printf, probit, pvalue,
		qlrtest, qqplot, quantreg, quit, rename, reset, restrict, rmplot, run, runs, scatters, tsplots,
		sdiff, set, setinfo, setobs, setmiss, shell, smpl, spearman, sprintf, square, sscanf, store,
		summary, system, tabprint, textplot, tobit, tsls, var, varlist, vartest, vecm, vif, panplot,
		wls, xcorrgm, xtab, mpi, gibbs, return, params, pkg, midasreg, johansen, bkw, panspec, stdize},
	morekeywords=[2]{abs, acos, acosh, aggregate, argname, asin, asinh, atan, atanh, bessel,
		BFGSmax, bkfilt, boxcox, bwfilt, cdemean, cdf, cdiv, ceil, cholesky, chowlin,
		cmult, cnorm, colname, colnames, cols, cos, cosh, cov,
		critical, cum, deseas, det, diag, diagcat, digamma, dnorm, dsort,
		eigengen, eigensym, eigsolve, epochday, errmsg, exp, fcstats, fdjac, fft,
		ffti, filter, firstobs, floor, fracdiff, gammafun, getenv, ghk, gini, ginv,
		halton, hdprod, hpfilt, I, imaxc, imaxr, imhof, iminc, iminr, inbundle,
		infnorm, inlist, int(, inv, invcdf, invmills, invpd, irf, irr, isconst,
		isnan, isnull, kdensity, kfilter, ksimul, ksmooth, kurtosis, lastobs, ldet,
		lincomb, ljungbox, lngamma, log, log10, log2, loess, lower,
		lrvar, max, maxc, maxr, mcorr, mcov, mcovg, mean, meanc, meanr,
		median, mexp, min, minc, minr, missing, misszero, mlag, mnormal, mols,
		monthlen, movavg, mrandgen, mread, mreverse, mrls, mshape, msortby, muniform,
		mwrite, mxtab, nadarwat, nelem, ngetenv, nobs, normal, npv, NRmax, nullspace,
		obs, obslabel, obsnum, ok, onenorm, ones, pdf, pmax,
		pmean, pmin, pnobs, polroots, polyfit, princomp, psd, psdroot, pshrink,
		pxsum, qform, qnorm, qrdecomp, quadtable, quantile, randgen, randgen1, randint, rank,
		ranking, rcond, readfile, remove, replace, resample, round, rownames, rows, sd,
		sdc, selifc, selifr, seq, simann, sin, sinh, skewness, sort,
		sortby, sqrt, sst, strlen, strncmp, strsplit, strstr, strstrip, strsub,
		sum, sumall, sumc, sumr, svd, tan, tanh, toepsolv, tolower, tr,
		transp, trimr, typestr, uniform, uniq, unvech, upper, urcpval, values,
		varname, varnum, varsimul, vec, vech, weekday, wmean, wsd, wvar, xmax,
		xmin, xpx, zeromiss, zeros, bwrite, bread, mpibcast, mpireduce, array, defbundle,
		mat2list, strftime, fzero, tdisagg, kpsscrit, kmeans, getkeys, hflags, hfplot, _},
	morekeywords=[3]{bool, int, list, matrix, scalar, series, string, bundle,
		void, bundles, null, const, strings},
	morekeywords=[4]{\$nobs, \$stopwatch, \$sysinfo, \$now, \$model, \$result,
		\$uhat, \$yhat, \$version, \$workdir, \$h, \$ahat, \$ec, \$gretldir,
		\$fcast, \$fcse, \$system},
	%   alsoletter={-},
	sensitive=false,
	morecomment=[l]{\#},
	morecomment=[l][\color{hanslgreen}]{--},
	morecomment=[s]{/*}{*/},
	morestring=[b]"
}
\lstdefinestyle{hansl}{
	belowcaptionskip=1\baselineskip,
	breaklines=true,
	frame=L,
	xleftmargin=\parindent,
	language=Hansl,
	showstringspaces=false,
	basicstyle={\ttfamily\small},
	keywordstyle={\bfseries\color{hanslred}},
	keywordstyle=[2]{\color{hanslteal}},
	keywordstyle=[3]{\bfseries\color{hanslgreen}},
	keywordstyle=[4]{\bfseries\color{hanslgreen}},
	commentstyle={\color{hanslblue}},
	stringstyle={\color{hanslmagenta}}
}
\lstdefinestyle{hansllarge}{
	belowcaptionskip=1\baselineskip,
	breaklines=true,
	frame=L,
	xleftmargin=\parindent,
	language=Hansl,
	showstringspaces=false,
	basicstyle={\ttfamily\large},
	keywordstyle={\bfseries\color{hanslred}},
	keywordstyle=[2]{\color{hanslteal}},
	keywordstyle=[3]{\bfseries\color{hanslgreen}},
	keywordstyle=[4]{\bfseries\color{hanslgreen}},
	commentstyle={\color{hanslblue}},
	stringstyle={\color{hanslmagenta}}
}
\lstdefinestyle{hanslfoot}{
	belowcaptionskip=1\baselineskip,
	breaklines=true,
	frame=L,
	xleftmargin=\parindent,
	language=Hansl,
	showstringspaces=false,
	basicstyle={\ttfamily\footnotesize},
	keywordstyle={\bfseries\color{hanslred}},
	keywordstyle=[2]{\color{hanslteal}},
	keywordstyle=[3]{\bfseries\color{hanslgreen}},
	keywordstyle=[4]{\bfseries\color{hanslgreen}},
	commentstyle={\color{hanslblue}},
	stringstyle={\color{hanslmagenta}}
}
\lstset{
	columns=fullflexible,
	% Do not interpret code as TeX: @ is a Python operator.
	escapechar=,
	style=hansl,
	literate=
	{ +i }{+i }{4}
	{.*}{ * }{2}
	{run-}{run-}{4}
	{.rows}{rows}{5}
	{.cols}{cols}{5}
	{~lags}{lags }5
	{~freq}{freq }5
	{pvalue(}{{\textcolor{hanslteal}{pvalue}(}}7
	{~sortby}{sortby }7
	{~varlist}{varlist }8
	{~varname}{varname }8
	{~series}{series}7
	{~series~}{series }8
	{~bundle~}{bundle }7
	{~resample}{resample }9
	{~equation}{equation }9
}
\def\inline{\lstinline[basicstyle={\normalsize\ttfamily}]}

% Colors
% \definecolor{hanslgreen}{cmyk}{.67,0,.37,.45}
\definecolor{hanslgreen}{cmyk}{.87,0,.91,.45}
\definecolor{hanslred}{cmyk}{0,.75,.75,.35}
\definecolor{hanslblue}{cmyk}{1,1,0,0} % {rgb}{0,0,1}
\definecolor{hanslteal}{cmyk}{1,0,.45,0} %{.01,0,.45,1}
\definecolor{hanslmagenta}{cmyk}{0,.96,0,0}
\definecolor{hanslblack}{cmyk}{0,0,0,1}
\definecolor{pythgreen}{cmyk}{.65,0,.65,.35}
\definecolor{pythtype}{cmyk}{.25,.45,0,0}
%\definecolor{apiblue}{cmyk}{.65,.35,0,.60}
%HTML
% \definecolor{hanslgreen}{HTML}{008C2E}
%\definecolor{hanslgreen}{HTML}{008C00}
%\definecolor{hanslred}{HTML}{A60000}
%\definecolor{hanslblue}{HTML}{0000FF}
%\definecolor{hanslteal}{HTML}{00FF8C}
%\definecolor{hanslmagenta}{HTML}{FF0AFF}
%\definecolor{hanslblack}{HTML}{000000}
%\definecolor{pythgreen}{HTML}{00A600}
%\definecolor{pythtype}{HTML}{BF8CFF}
\definecolor{apiblue}{HTML}{24476B}
