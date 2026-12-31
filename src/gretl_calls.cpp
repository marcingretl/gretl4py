/*
 *  gretl -- Gnu Regression, Econometrics and Time-series Library
 *  Copyright (C) 2001 Allin Cottrell and Riccardo "Jack" Lucchetti
 *
 *  gretl4py -- Python bindings for gretl
 *  Copyright (C) 2024 Marcin Błażejowski
 *
 *  This program is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  This program is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU General Public License for more details.
 *
 *  You should have received a copy of the GNU General Public License
 *  along with this program. If not, see <http://www.gnu.org/licenses/>.
 *
 */

#include "gretl4py.h" /* MUST be at the first position!!! */
#include "gretl4py_utils.h"
#include "gretl4py_packages.h"
#include "gretl_calls.h"
#include "gretl4py_run_hansl.h"
#include "gretl4py_internals.h"
#include <gretl/libset.h>
extern "C" {
#include <gretl/gretl_string_table.h>
#include <gretl/gretl_typemap.h>
#include <gretl/gretl_www.h>
#include <gretl/gretl_zip.h>
#include <gretl/gretl_foreign.h>
#include <gretl/adf_kpss.h>
#include <gretl/boxplots.h>
}
#include <random>
#include <sstream>
#include <iomanip>

#if defined(_WIN32)
  #include <gretl/gretl_win32.h>
  #ifdef E_BOUNDS
    #undef E_BOUNDS // Windows SDK defines E_BOUNDS as an HRESULT macro (0x8000000B), which conflicts with libgretl's GretlError::E_BOUNDS enumerator.
  #endif
#else
  #include <curl/curl.h>
#endif

#if (defined __GNUC__) && !(defined __clang__)
  #define COMPILER_IDENT "GCC " __VERSION__
#else
  #define COMPILER_IDENT __VERSION__
#endif

// external symbols
extern "C" {
    double bvnorm_cdf(double rho, double a, double b); // from gretl_normal.c
    int update_addons_index(PRN* prn);                 // from addons_utils.c
}

// global variables used outside this file
std::unordered_set<std::string> user_vars; // registry of user variables

namespace {
static int gretl4py_verbose = 0;
static GretlPrint global_printer = GretlPrint();
static ConfigPaths libgretl_paths = {};

// Commands supporting the --plot option.
constexpr bool cmd_plot_opt_ok(GretlCmdIndex ci)
{
    return ci == CORR || ci == CORRGM || ci == CUSUM || ci == FCAST || ci == FREQ || ci == HURST || ci == LEVERAGE ||
           ci == PERGM || ci == QLRTEST || ci == XCORRGM;
}

// Commands supporting the --output option.
constexpr bool cmd_output_opt_ok(GretlCmdIndex ci)
{
    return ci == GNUPLOT || ci == BXPLOT || ci == HFPLOT || ci == PANPLOT || ci == QQPLOT || ci == KDPLOT ||
           ci == SCATTERS || ci == RMPLOT;
}

std::string extract_varname(std::string formula)
{
    //
    // extract user var name from formula
    // note: if used only in one place (gretl_generate) must be rewritten as lambda!!!
    //
    static const std::array<std::string_view, 10> keywords{
        "arrays", "bundle", "bundles", "list", "matrix", "matrices", "scalar", "series", "string", "strings"};

    gretl4py_trim(formula);

    // step 1: remove leading keyword (if present)
    std::istringstream iss(formula);
    std::string first, second;
    iss >> first >> second;

    if (std::find(keywords.begin(), keywords.end(), first) != keywords.end() && !second.empty()) {
        formula = formula.substr(first.size());
        gretl4py_trim(formula);
    }

    // step 2: if '=' is present, extract varname before it
    const size_t eql_pos = formula.find('=');
    std::string varname;

    if (eql_pos != std::string::npos) {
        varname = formula.substr(0, eql_pos);
    } else {
        varname = formula;
    }

    return gretl4py_trim(varname);
}

} // namespace

//////////////////////////////////////////////////
// module related tools
//////////////////////////////////////////////////
void gretl4py_init(void)
{
    //
    // module initialization (including libgretl initialization)
    //
    // check libgretl version
    if (libgretl_version() < LIBGRETL_MIN_VER)
        throw std::runtime_error("gretl4py requires libgretl-1.0 version " + std::to_string(LIBGRETL_MIN_VER) +
                                 " or higher");

    // initialize libgretl
    libgretl_init();

    // flag the fact that we're coming from python
    gretl_set_python_mode();

    // libgretl path initialization
#ifdef __APPLE__
    // use the bundled Open MPI launcher on macOS
    if (const char* env = std::getenv("GRETL_MPIEXEC"); env && *env) {
        if (std::strlen(env) >= sizeof libgretl_paths.mpiexec)
            throw std::runtime_error("GRETL_MPIEXEC path is too long");
        std::strcpy(libgretl_paths.mpiexec, env);
    }
#endif
    gretl_set_paths(&libgretl_paths);

    // we set/update user workdir, gretldir and dotdir to gretl4py specific
    py::module_ pathlib = py::module_::import("pathlib");
    py::object start = pathlib.attr("Path").attr("cwd")();
    std::string start_dir = py::str(start);

    if (int err = gretl_set_path_by_name("workdir", start_dir.c_str()))
        handle_gretl_error(err);
    if (const char* env = std::getenv("GRETL_HOME"); env) {
        if (int err = gretl_set_path_by_name("gretldir", env))
            handle_gretl_error(err);

        std::filesystem::path dotdir_path = std::filesystem::path(std::string(env)) / "tmp";

        // Ensure the trailing directory separator expected by libgretl.
        dotdir_path += std::filesystem::path::preferred_separator;
        const std::string dotdir = dotdir_path.string();

        if (int err = gretl_set_path_by_name("dotdir", dotdir.c_str()))
            handle_gretl_error(err);

        // we set up environment variable to for gretlmpi
#ifdef _WIN32
        _putenv_s("GRETL4PY_DOTDIR", dotdir.c_str());
#else
        setenv("GRETL4PY_DOTDIR", dotdir.c_str(), 1);
#endif
    }

    // read and set GRETL_PLUGIN_PATH if available
    if (const char* env = std::getenv("GRETL_PLUGIN_PATH"); env)
        set_gretl_plugin_path(env);

    // read and set GRETL4PY_VERBOSE if available
    if (const char* env = std::getenv("GRETL4PY_VERBOSE"); env)
        gretl4py_verbose = std::atoi(env);

    // force updating addons index
    if (int err = update_addons_index(global_printer.prn_ptr())) {
        global_printer.print();
        handle_gretl_error(err);
    }

    // plotting initialization
    // Note: we copy gnuplot path to libgretl_paths to preserve it for subseqent calls to gretl_update_paths()
    GretlPlot::init_executor();
    if (int err = gretl_set_path_by_name("gnuplot", GretlPlot::get_executor_path().c_str()))
        handle_gretl_error(err);

    // verbose output
    if (gretl4py_verbose)
        std::printf("libgretl initialized\n");
}

void gretl4py_cleanup(void)
{
    py::gil_scoped_acquire gil;
    int err = 0;

    // make sure all C++ objects are destroyed while libgretl still a lives
    for (const auto& name : user_vars) {
        err = user_var_delete_by_name(name.c_str(), nullptr);
        if (err) {
            std::cerr << "Failed to delete '" + name + "': ";
            std::cerr << errmsg_get_with_default(err) << std::endl;
        }
#if GRETL_PYBIND11_DEBUG
        else {
            std::cout << "Variable '" + name + "' deleted" << std::endl;
        }
#endif // GRETL_PYBIND11_DEBUG
    }

    GretlPackage::clear_registry();
    libgretl_cleanup();
    if (gretl4py_verbose)
        std::printf("libgretl cleaned up\n");
}

GretlBundlePtr about(bool do_print)
{
    static const std::unordered_set<std::string> lgretl_strings = {
        "dotdir", "gnuplot", "gretldir", "seats", "tramo", "tramodir", "workdir", "x12a", "x12adir"};
    GretlBundlePtr gb_strings = std::make_shared<GretlBundle>();
    GretlBundlePtr res = std::make_shared<GretlBundle>();
    std::string mod_ver, lg_ver, py11_ver;
    gretl_bundle* b = nullptr;
    int err = 0;

    b = get_sysinfo_bundle(&err);
    if (err)
        handle_gretl_error(err);
    GretlBundlePtr gb_sysinfo = std::make_shared<GretlBundle>(b);

    gretl_push_c_numeric_locale();

    mod_ver = std::string(GRETL4PY_VERSION).substr(0, 4);
    py11_ver = std::to_string(PYBIND11_VERSION_MAJOR) + "." + std::to_string(PYBIND11_VERSION_MINOR) + "." +
               std::to_string(PYBIND11_VERSION_PATCH);
    lg_ver = std::to_string(libgretl_version());

    // Built-in strings
    for (const auto& name : lgretl_strings) {
        const char* value = get_built_in_string_by_name(name.c_str());

        gb_strings->set_element<std::string>(name, value ? std::string(value) : std::string{});
    }

    // we construct res bundle
    res->set_element<std::string>("mod_ver", mod_ver);
    res->set_element<std::string>("py11_ver", py11_ver);
    res->set_element<std::string>("lg_ver", lg_ver);
    res->set_element<GretlBundlePtr>("sysinfo", gb_sysinfo);
    res->set_element<GretlBundlePtr>("built_in_strings", gb_strings);

    if (do_print || gretl4py_verbose) {
        std::cout << gretl4py_logo() << "\ngretl4py v" << mod_ver << " [" << COMPILER_IDENT << "]\n"
                  << "\t+ pybind11     v" << py11_ver << '\n'
                  << "\t+ libgretl-1.0 v" << lg_ver << "\n"
                  << "\t+ gptranslate  v" << GretlPlot::get_executor_version() << "\n\n"
                  << "contact: marcin[at]gretlconference.org\n";
        std::cout << "\nlibgretl $sysinfo:\n";
        gb_sysinfo->print<void>();
        std::cout << "libgretl built-in strings:\n";
        gb_strings->print<void>();
        std::cout << "gretl_plugin_path = " << gretl_plugin_path() << '\n'
                  << "MPI launcher      = " << gretl_mpiexec() << "\n\n";
    }

    gretl_pop_c_numeric_locale();

    return res;
}

void set_mpi_launcher(const std::filesystem::path& path)
{
    //
    // we allow a user to define mpiexec to use
    //
    const std::string path_str = path.string();

    if (path_str.empty() || path_str.find('\0') != std::string::npos)
        throw std::invalid_argument("Invalid MPI launcher path");
    if (path_str.size() >= sizeof libgretl_paths.mpiexec)
        throw std::runtime_error(path_str + " path is too long");
    const std::string current_gnuplot = gretl_gnuplot_path();

    // we set mpiexec and restore gnuplot
    // NOTE: we cannot do it via libgretl_paths due to possible ABI mismatch on windows (--enable-pkgbuild)
    std::strcpy(libgretl_paths.mpiexec, path_str.c_str());
    const int err = gretl_update_paths(&libgretl_paths, OPT_NONE);
    const int err2 = gretl_set_path_by_name("gnuplot", current_gnuplot.c_str());

    if (err)
        handle_gretl_error(err);
    if (err2)
        handle_gretl_error(err2);
}

//////////////////////////////////////////////////
// classes
//////////////////////////////////////////////////
//
// GretlPrint class methods
//
GretlPrint::GretlPrint(PrnType prn_type) : prn_type_(prn_type)
{
    int err = 0;

    prn_ = gretl_print_new(this->prn_type_, &err);
    if (err)
        handle_gretl_error(err);
}

GretlPrint::~GretlPrint(void)
{
    if (prn_ != nullptr)
        gretl_print_destroy(prn_);
}

PRN* GretlPrint::prn_ptr(void)
{
    // at first we always reset a buffer
    if (prn_type_ == GRETL_PRINT_BUFFER) {
        const int err = gretl_print_reset_buffer(prn_);

        if (err)
            handle_gretl_error(err);
    }

    return prn_;
}

void GretlPrint::print(void)
{
    const char* buf = gretl_print_get_buffer(prn_);

    if (buf != nullptr && *buf != '\0')
        py::print(buf); //as of 2025-08-22 we don't print empty line
}

const char* GretlPrint::get_buffer(void)
{
    return gretl_print_get_buffer(prn_);
}

//
// TemporaryUserVar class methods
//
TemporaryUserVar::~TemporaryUserVar(void) noexcept
{
    // Unregister all temporary libgretl variables.
    for (const auto& name : names) {
        const int err = user_var_delete_by_name(name.c_str(), nullptr);

        if (!err) {
            user_vars.erase(name);
        } else {
            std::cerr << "Failed to delete temporary variable '" << name << "': " << errmsg_get_with_default(err)
                      << std::endl;
        }
    }
}

template <typename T>
[[nodiscard]] std::string TemporaryUserVar::register_user_var(const T& obj)
{
    //
    // Generate a temporary name for an object registered in libgretl.
    //
    if constexpr (!std::is_same_v<T, py::list> && !std::is_same_v<T, GretlBundle> && !std::is_same_v<T, GretlMatrix>) {
        static_assert(always_false<T>, "TemporaryUserVar::register_user_var(): unsupported type");
    }

    std::ostringstream ss;
    thread_local std::mt19937_64 gen(std::random_device{}());
    thread_local std::uniform_int_distribution<uint64_t> dist;

    ss << "_tmpgretl4pyuv_" << std::hex << std::setw(16) << std::setfill('0') << dist(gen);
    std::string tmp_var_name = ss.str();

    if constexpr (std::is_same_v<T, GretlMatrix>) {
        // Register the existing matrix without copying its data.
        gretl_temporary_user_var_ptr uv(alt_user_var_add(tmp_var_name.c_str(), GRETL_TYPE_MATRIX, obj.get_ptr()));

        if (!uv)
            handle_gretl_error(E_ALLOC);
        borrowed_.push_back(std::move(uv));
    } else {
        genr<T>(tmp_var_name, obj);
        names.push_back(tmp_var_name);
    }

    return tmp_var_name;
}
template std::string TemporaryUserVar::register_user_var<GretlBundle>(const GretlBundle&);
template std::string TemporaryUserVar::register_user_var<GretlMatrix>(const GretlMatrix&);
template std::string TemporaryUserVar::register_user_var<py::list>(const py::list&);

//////////////////////////////////////////////////
// functions
//////////////////////////////////////////////////
template <GretlCmdIndex CI, typename T>
gretlopt unpack_kwargs_command(T& dataset, const py::kwargs& kwargs, GretlPlot* plotter)
{
    //
    // unpack kwargs for libgretl's command interfaces
    // note: for tests, there is dedicated unpack_kwargs_test()
    // important: if dataset is not required, please call with 'std::nullptr_t dataset = nullptr;'!!!
    //
    static_assert(std::is_same_v<T, GretlDatasetPtr> || std::is_same_v<T, std::nullptr_t>,
                  "dataset must be GretlDatasetPtr or std::nullptr_t");
    gretlopt opt = OPT_NONE;

    // remove non-persistent option parameters left by previous calls
    clear_stored_options_for_command(CI);

    if (py::len(kwargs) > 0) {
        for (auto& item : kwargs) {
            if (!is_pystr(item.first))
                throw std::invalid_argument("option key must be a string");
            const std::string& key = item.first.cast<std::string>();

            // commands special (including banned options)
            if constexpr (CI == GNUPLOT || CI == SCATTERS || CI == BXPLOT) {
                // matrix-based plots are handled separately by gretl.plot()
                if (key == "matrix")
                    throw std::invalid_argument("for matrix-based plots, use gretl.Matrix.plot() instead");
            }
            if constexpr (CI == GNUPLOT) {
                if (key == "input")
                    throw std::invalid_argument("for gnuplot script-based plots, use gretl.plot() instead");
                if (key == "inbuf")
                    throw std::invalid_argument("option '--" + key + "' is not supported");
            }
            if constexpr (cmd_plot_opt_ok(CI)) {
                if (key == "plot" && is_pystr(item.second) && item.second.cast<std::string>() == "display") {
                    if (!plotter)
                        throw std::logic_error("no plotter available");
                    gretl_valid_long_opt(opt, CI, key, py::handle(), plotter->filename().c_str());
                    continue;
                }
            }

            // special case: we use GretlDataset class object passed by kwargs
            if constexpr (std::is_same_v<T, GretlDatasetPtr>) {
                if (key == "data") {
                    dataset = item.second.cast<GretlDatasetPtr>();
                    continue;
                }
            }

            // the output option is handled separately for graphical commands
            if constexpr (cmd_output_opt_ok(CI)) {
                if (key == "output" && plotter)
                    continue;
            }

            // finally, we evaluate options
            gretl_valid_long_opt(opt, CI, key, item.second);
        }
    }

    // if no dataset was supplied, use the default dataset
    if constexpr (std::is_same_v<T, GretlDatasetPtr>) {
        if (!dataset)
            dataset = GretlDataset::default_dataset();
    }

    // configure output for graphical commands
    if constexpr (cmd_output_opt_ok(CI)) {
        if (plotter) {
            // Check whether the output is a native graphical format.
            static const std::unordered_set<std::string> formats = {
                ".eps", ".pdf", ".png", ".emf", ".html", ".svg", ".fig", ".tex", ".tikz"};

            // By default, display the graph.
            const std::string filename = kwargs.contains("output") ? kwargs["output"].cast<std::string>() : "display";

            if (filename == "display") {
                // Register a temporary output file for graphical display.
                gretl_valid_long_opt(opt, CI, "output", py::handle(), plotter->filename().c_str());
            } else {
                // Register the requested output file.
                gretl_valid_long_opt(opt, CI, "output", py::handle(), filename.c_str());

                // Preserve output files that are not native graphical formats.
                const std::string ext = std::filesystem::path(filename).extension().string();

                if (formats.find(ext) == formats.end())
                    plotter->store(filename);
            }
        }
    }

    return opt;
}
//NOTE: we make explicit template instantiations only for call from external TU
template gretlopt unpack_kwargs_command<BXPLOT, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<CORR, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<DATAMOD, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<DISCRETE, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<DUMMIFY, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<FCAST, GretlDatasetPtr>(GretlDatasetPtr&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<GNUPLOT, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<PCA, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<RENAME, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<SCATTERS, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<SETOBS, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<SMPL, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<SQUARE, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<STDIZE, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<STORE, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<SUMMARY, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<XCORRGM, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<XTAB, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);
template gretlopt unpack_kwargs_command<FREQ, std::nullptr_t>(std::nullptr_t&, const py::kwargs&, GretlPlot*);

void do_set(const std::string& key, const std::string& value, const py::kwargs& kwargs)
{
    //
    // interface to libgretl's set
    //
    GretlDatasetPtr dataset = nullptr;
    int err = 0;

    // we unpack kwargs at first
    gretlopt opt = unpack_kwargs_command<SET>(dataset, kwargs);

    // we do the job
    err = execute_set(key.empty() ? nullptr : key.c_str(),
                      value.empty() ? nullptr : value.c_str(),
                      dataset ? dataset->dset : nullptr,
                      opt,
                      global_printer.prn_ptr());
    global_printer.print();
    if (err)
        handle_gretl_error(err);
}

// T = { std::string ; py::list }
template <typename T>
py::object do_gretl_summary(const T& varlist, const py::kwargs& kwargs)
{
    //
    // interface to libgretl's 'summary' command
    //
    // here we deal with --matrix=matrix case
    if (kwargs.contains("matrix")) {
        if (!varlist.empty())
            throw std::invalid_argument("varlist and matrix cannot be specified together");
        auto obj = kwargs["matrix"];

        if (!is_pygretlmatrix(obj))
            throw std::invalid_argument("matrix must be a gretl.Matrix instance");
        auto mat = obj.cast<GretlMatrixPtr>();
        auto kwargs_copy = copy_dict_or_kwargs<py::kwargs>(kwargs);

        kwargs_copy.attr("pop")("matrix");
        return mat->summary(kwargs_copy);
    }

    auto dataset = GretlDataset::default_dataset();

    if (!dataset)
        handle_gretl_error(E_NODATA);

    return dataset->summary(varlist, kwargs);
}
template py::object do_gretl_summary<std::string>(const std::string&, const py::kwargs&);
template py::object do_gretl_summary<py::list>(const py::list&, const py::kwargs&);

// T = { GretlDataset ; void }
template <typename T>
void do_gretl_print(const std::string& varlist, const py::kwargs& kwargs)
{
    //
    // this function mimics libgretl's 'print' command
    // note: this is a general printer, so some classes may have own implementations
    //
    GretlDatasetPtr dataset = nullptr;
    gretl_list_ptr varlist_ptr{nullptr};
    gretlopt opt = OPT_NONE;
    int err = 0;

    // lambda for generating list of variables to print
    auto make_varlist = [&varlist, &dataset](void) -> gretl_list_ptr
    {
        gretl_list_ptr varlist_ptr{nullptr};

        if (varlist.empty()) {
            // "print " i.e. without options given
            varlist_ptr.reset(full_var_list(dataset->dset, nullptr));
        } else {
            varlist_ptr = dataset->gretllist(varlist);
        }

        return varlist_ptr;
    };

    if (py::len(kwargs) > 0) {
        opt = unpack_kwargs_command<PRINT>(dataset, kwargs);
    } else {
        // if we don't have kwargs, we must assign dataset manually
        dataset = GretlDataset::default_dataset();
    }

    // define object to print
    if constexpr (std::is_same_v<T, GretlDataset>) {
        // for GretlDataset, we _do not_ print user-define variables
        varlist_ptr = make_varlist();
    } else {
        // we look for variables in dataset _only_ if there is no uservar
        if (get_user_var_by_name(varlist.c_str()) == nullptr && dataset)
            varlist_ptr = make_varlist();
    }
    if (err)
        handle_gretl_error(err);

    // based on 'interact.c' (but we don't allow for string literals)
    if (opt & OPT_L) {
        err =
            printdata(nullptr, varlist.c_str(), dataset ? dataset->dset : nullptr, OPT_NONE, global_printer.prn_ptr());
    } else {
        err = printdata(varlist_ptr.get(),
                        varlist_ptr ? nullptr : varlist.c_str(),
                        dataset ? dataset->dset : nullptr,
                        opt,
                        global_printer.prn_ptr());
    }
    global_printer.print();
    if (err)
        handle_gretl_error(err);
}
template void do_gretl_print<void>(const std::string&, const py::kwargs&);
template void do_gretl_print<GretlDataset>(const std::string&, const py::kwargs&);

double do_gretl_get_pvalue(const std::string& dist, double value, const py::array_t<double>& params)
{
    //
    // An interface to libgretl's gretl_get_pvalue
    //
    return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_PVAL>(dist.substr(0, 1), value, params);
}

void do_gretl_varlist(const py::kwargs& kwargs)
{
    //
    // function mimics libgretl's 'varlist' command
    //
    GretlDatasetPtr dataset = nullptr;

    auto opt = unpack_kwargs_command<VARLIST>(dataset, kwargs);

    // we do the job (based on interact.c)
    if (opt & OPT_T) {
        list_user_vars_of_type(dataset ? dataset->dset : nullptr, global_printer.prn_ptr());
    } else if (opt & OPT_S) {
        print_scalars(global_printer.prn_ptr());
    } else if (opt & OPT_A) {
        list_ok_dollar_vars(dataset ? dataset->dset : nullptr, global_printer.prn_ptr());
    } else {
        if (!dataset)
            handle_gretl_error(E_NODATA);
        list_series(dataset->dset, opt, global_printer.prn_ptr());
    }
    global_printer.print();
}

py::object do_gretl_include(const std::string& filename)
{
    //
    // this function mimics libgretl's 'include' command
    // for now it acts as factory function for GretlPackage class
    //
    std::filesystem::path file_path(filename);
    std::string basename = file_path.stem().string();
    std::string suffix = (file_path.extension() == ".gfn" || file_path.extension() == ".zip")
                             ? file_path.extension().string()
                             : ""; // we check if we deal with suffix-ed string or just basename

    // we load the package
    auto pkg = GretlPackage::load_package(basename, suffix);

    // get list of exported function names
    py::object obj = py::cast(pkg);
    py::object func_list = obj.attr("get_functions")();

    // import the 'gretl' module dynamically
    py::module_ gretl_mod = py::module_::import("gretl");

    // for each function, attach a Python callable:
    // pkg.fname = lambda **kwargs: ::_function_exec(fname, **kwargs)
    for (const py::handle& py_fname : func_list) {
        py::str fname = py::str(py_fname);

        // create a wrapper bound to this function name and obj
        py::object wrapper = py::cpp_function([obj, fname](const py::args& args, const py::kwargs& kwargs) -> py::object
                                              { return obj.attr("_function_exec")(fname, *args, **kwargs); });

        // set it as an attribute on the object
        gretl_mod.attr(fname) = wrapper;
    }

    return obj;
}

void do_gretl_pkg(const std::string& action, const std::string& pkgname, const py::kwargs& kwargs)
{
    //
    // function which mimics libgretl's 'pkg' command
    // Note: as for now we support only basic operations
    //
    auto gretl_package_check_dependencies = [](const std::filesystem::path& localfile) -> int
    {
        //
        // based on code in 'interact.c'
        // note: localfile is a full path to already installed package (gfn or zip)
        //
        strings_array_ptr depends(nullptr, StringsArrayDeleter{});
        std::filesystem::path gfnname; // full path to .gfn
        int ndeps = 0, err = 0;

        // map zip -> gfn
        if (localfile.extension() == ".zip") {
            gfnname = localfile.parent_path() / localfile.stem() / (localfile.stem().string() + ".gfn");
        } else {
            gfnname = localfile;
        }
        char** raw_ptr = package_peek_dependencies(gfnname.string().c_str(), &ndeps);
        if (raw_ptr) {
            depends.get_deleter().nstrs = ndeps;
            depends.reset(raw_ptr);
        }

        // we do the job (install dependencies)
        if (depends) {
            for (int i = 0; i < ndeps && !err; ++i) {
                gretl_gchar_ptr dependency_path(gretl_function_package_get_path(depends.get()[i], PKG_ALL));
                if (!dependency_path)
                    do_gretl_pkg("install", std::string(depends.get()[i]), py::dict());
            }
        }

        return err;
    };

    std::nullptr_t fake_dataset = nullptr;
    std::filesystem::path pkgname_as_path(pkgname);
    int err = 0;

    // we check options
    auto opt = unpack_kwargs_command<PKG>(fake_dataset, kwargs);

    err = incompatible_options(opt, static_cast<gretlopt>(OPT_L | OPT_S));
    if (err)
        handle_gretl_error(err);

    // we allow only .zip or .gfn (lowercase!!!)
    std::string suffix = pkgname_as_path.extension().string();

    if (!suffix.empty() && suffix != ".zip" && suffix != ".gfn")
        throw std::invalid_argument("unsupported file type: " + suffix);

    // we do the job
    if (action == "install") {
        gretl_gchar_ptr pkgname_remote_c{nullptr}; // to avoid memory-leak when got 'char *'
        std::filesystem::path localfile;
        std::string gretldir = get_built_in_string_by_name("gretldir");
        std::filesystem::path functions_dir = std::filesystem::path(gretldir) / "functions";
        bool local = (opt & OPT_L) ? true : false;
        bool staging = (opt & OPT_S) ? true : false;

        // installation
        if (local) {
            // local installation
            localfile = functions_dir / pkgname_as_path.filename();
            py::print("installing package:", pkgname, "->", localfile.string());
            err = gretl_copy_file(pkgname.c_str(), localfile.string().c_str());
        } else {
            // we retrieve package from SF
            std::string pkgname_remote;
            bool try_gfn = false;

            if (staging) {
                pkgname_remote = pkgname;
            } else {
                pkgname_remote_c.reset(retrieve_remote_pkg_filename(pkgname.c_str(), &err));
                if (err)
                    handle_gretl_error(err);
                pkgname_remote = pkgname_remote_c.get();
            }
            localfile = functions_dir / pkgname_remote;
            py::print("installing:", pkgname_remote, "->", localfile.string());

            // we add .zip if file has no suffix
            if (!has_suffix(pkgname_remote_c.get(), ".zip") && !has_suffix(pkgname_remote_c.get(), ".gfn")) {
                pkgname_remote.append(".zip");
                try_gfn = true;
            }
            err = retrieve_remote_function_package(pkgname_remote.c_str(), localfile.string().c_str(), staging);
            if (err && try_gfn) {
                // we try .gfn if .zip does not exist
                pkgname_remote.replace(pkgname_remote.size() - 3, 3, "gfn");
                err = retrieve_remote_function_package(pkgname_remote.c_str(), localfile.string().c_str(), staging);
            }
        }
        if (err)
            handle_gretl_error(err);

        // special handling of .zip-s
        if (localfile.extension() == ".zip") {
            err = gretl_unzip_into(localfile.string().c_str(), functions_dir.string().c_str());
            if (err)
                handle_gretl_error(err);
            err = gretl_remove(localfile.string().c_str());
            if (err)
                handle_gretl_error(err);
        }

        // we install dependencies
        err = gretl_package_check_dependencies(localfile);
        if (err)
            handle_gretl_error(err);

        py::print("package installed successfully:", local ? pkgname_as_path.filename().string() : pkgname);
    } else if (action == "query") {
        auto pkg = GretlPackage::load_package(pkgname, "", false);
        py::print(pkg->repr_impl());
    } else {
        throw std::invalid_argument("unsupported action: " + action);
    }
}

//T == { std::filesystem::path (if script is a path to file (i.e. we do want to 'run' it)) ; std::string }
template <typename T>
void gretl_hansl_execute(const T& script)
{
    //
    // function which executes hansl code
    //
    if constexpr (std::is_same_v<T, std::filesystem::path>) {
        if (!std::filesystem::exists(script) || !std::filesystem::is_regular_file(script))
            handle_gretl_error(E_FOPEN, script.string());
    } else if constexpr (!std::is_same_v<T, std::string>) {
        static_assert(always_false<T>, "gretl_hansl_execute(): unknown type");
    }
    GretlPlot::init_queue(); // Initialize the plot queue before executing hansl.
    const int err = gretl_execute_script<T>(script);

    if (err)
        handle_gretl_error(err);

    // Execute all generated Matplotlib scripts after hansl finishes.
    GretlPlot::drain_queue();
}
template void gretl_hansl_execute<std::filesystem::path>(const std::filesystem::path&);
template void gretl_hansl_execute<std::string>(const std::string&);

template <GretlFunIndex FI>
double gretl_get_pvalue_critval_pdf_cdf(const std::string& dist, double value, const py::object& param)
{
    //
    // general interface to selected libgretl functions from pvalues.c
    //
    // we check if we got one char
    if (dist.size() != 1)
        throw std::invalid_argument("'dist' takes just one character");

    // we look for distribution code (for "t", "z", etc.)
    const int dist_code = dist_code_from_string(dist.c_str());

    if (dist_code == static_cast<int>(D_NONE))
        throw std::invalid_argument("unknown distribution code: '" + dist + "'");

    // Keep an owned, contiguous parameter buffer until the libgretl call
    // returns. In particular, a converted NumPy array may be temporary.
    std::vector<double> params_vec;

    if (param.is_none()) {
        // No parameters supplied.
    } else if (is_pynumarray(param)) {
        const py::array src = py::cast<py::array>(param);

        if (src.ndim() == 0 || src.ndim() > 2 || (src.ndim() == 2 && (std::min)(src.shape(0), src.shape(1)) > 1))
            throw std::invalid_argument("params must be a vector");
        if (src.dtype().kind() == 'c')
            throw std::invalid_argument("params must be real");

        using ContiguousParams = py::array_t<double, py::array::c_style | py::array::forcecast>;
        auto arr = ContiguousParams::ensure(src);

        if (!arr)
            throw std::invalid_argument("params must be numeric");
        if (arr.size() > 0)
            params_vec.assign(arr.data(), arr.data() + arr.size());
    } else if (is_pynumeric(param)) {
        params_vec.push_back(py::cast<double>(param));
    } else if (is_pysequence(param)) {
        py::sequence seq = py::cast<py::sequence>(param);
        params_vec.reserve(seq.size());
        for (py::handle item : seq) {
            params_vec.push_back(py::cast<double>(item));
        }
    } else {
        throw std::invalid_argument("params must be None, int, float, list/tuple, or NumPy array");
    }

    // Validate the minimum number of parameters before calling libgretl.
    // Keep the existing single-character distribution-code interface.
    size_t required = 1;

    switch (dist_code) {
        case D_NORMAL:
        case D_LOGISTIC:
            required = 0;
            break;
        case D_SNEDECOR:
        case D_GAMMA:
        case D_BINOMIAL:
        case D_WEIBULL:
        case D_LAPLACE:
        case D_BINORM:
        case D_UNIFORM:
        case D_UDISCRT:
        case D_DW:
            required = 2;
            break;
        case D_JOHANSEN:
            required = 3;
            break;
        default:
            break;
    }
    if (params_vec.size() < required)
        throw std::invalid_argument("distribution '" + dist + "' requires at least " + std::to_string(required) +
                                    " parameter(s)");
    if constexpr (FI == GretlFunIndex::F_CDF) {
        if (dist_code == D_BINORM && params_vec.size() != 2)
            handle_gretl_error(E_ARGS);
    }

    // Some libgretl routines also record unused parameter slots (pvalue).
    // Supply enough initialized storage even for zero-parameter distributions.
    if (params_vec.size() < 3)
        params_vec.resize(3, 0.0);
    const double* params_ptr = params_vec.data();

    // actual work
    if constexpr (FI == GretlFunIndex::F_PVAL) {
        return gretl_get_pvalue(dist_code, params_ptr, value);
    } else if constexpr (FI == GretlFunIndex::F_CRIT) {
        return gretl_get_critval(dist_code, params_ptr, value);
    } else if constexpr (FI == GretlFunIndex::F_PDF) {
        return gretl_get_pdf(dist_code, params_ptr, value);
    } else if constexpr (FI == GretlFunIndex::F_CDF) {
        if (dist_code == D_BINORM) {
            return bvnorm_cdf(value, params_ptr[0], params_ptr[1]);
        } else {
            return gretl_get_cdf(dist_code, params_ptr, value);
        }
    } else if constexpr (FI == GretlFunIndex::F_INVCDF) {
        return gretl_get_cdf_inverse(dist_code, params_ptr, value);
    }
}

// T = { GretlMatrixPtr ; std::string ; py::sequence }
template <GretlFunIndex FI, typename T>
GretlMatrixPtr matrix_functions_wrapper(const std::string& dist, const T& src, const py::object& param)
{
    //
    // this is a wrapper for matrix operations for certain libgretl functions
    // note: function to call must be added to lambda
    //
    //lambda for selection underlying libgretl function
    auto F = [&](double x) -> double
    {
        if constexpr (FI == GretlFunIndex::F_PDF) {
            return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_PDF>(dist, x, param);
        } else if constexpr (FI == GretlFunIndex::F_CDF) {
            return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_CDF>(dist, x, param);
        } else if constexpr (FI == GretlFunIndex::F_PVAL) {
            return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_PVAL>(dist, x, param);
        } else if constexpr (FI == GretlFunIndex::F_CRIT) {
            return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_CRIT>(dist, x, param);
        } else if constexpr (FI == GretlFunIndex::F_INVCDF) {
            return gretl_get_pvalue_critval_pdf_cdf<GretlFunIndex::F_INVCDF>(dist, x, param);
        } else {
            static_assert(always_false<T>, "Unhandled GretlFunIndex");
        }
    };

    GretlMatrixPtr src_mat, res;

    // handle type T
    if constexpr (std::is_same_v<T, GretlMatrixPtr>) {
        if (src->is_complex())
            throw std::invalid_argument("given matrix is complex, should be real");
        src_mat = src;
    } else if constexpr (std::is_same_v<T, std::string>) {
        auto dataset = GretlDataset::default_dataset();

        if (!dataset)
            handle_gretl_error(E_DATA);
        src_mat = dataset->get_series(src);
    } else if constexpr (std::is_same_v<T, py::sequence>) {
        src_mat = std::make_shared<GretlMatrix>(src);
        if (src_mat->is_complex())
            throw std::invalid_argument("given matrix is complex, should be real");
    } else {
        static_assert(always_false<T>, "matrix_functions_wrapper(): unsupported type T");
    }

    // determine shape
    int rows = src_mat->rows();
    int cols = src_mat->cols();

    // allocate result array and fill it with numbers
    res = GretlMatrix::zeros(rows, cols);
    for (int i = 0; i < rows; ++i) {
        for (int j = 0; j < cols; ++j) {
            res->set_element(i, j, F(py::cast<double>(src_mat->get_element(i, j))));
        }
    }

    return res;
}
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PDF, GretlMatrixPtr>(const std::string&,
                                                                                       const GretlMatrixPtr&,
                                                                                       const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CDF, GretlMatrixPtr>(const std::string&,
                                                                                       const GretlMatrixPtr&,
                                                                                       const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PVAL, GretlMatrixPtr>(const std::string&,
                                                                                        const GretlMatrixPtr&,
                                                                                        const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CRIT, GretlMatrixPtr>(const std::string&,
                                                                                        const GretlMatrixPtr&,
                                                                                        const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_INVCDF, GretlMatrixPtr>(const std::string&,
                                                                                          const GretlMatrixPtr&,
                                                                                          const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PDF, std::string>(const std::string&,
                                                                                    const std::string&,
                                                                                    const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CDF, std::string>(const std::string&,
                                                                                    const std::string&,
                                                                                    const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PVAL, std::string>(const std::string&,
                                                                                     const std::string&,
                                                                                     const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CRIT, std::string>(const std::string&,
                                                                                     const std::string&,
                                                                                     const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_INVCDF, std::string>(const std::string&,
                                                                                       const std::string&,
                                                                                       const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PDF, py::sequence>(const std::string&,
                                                                                     const py::sequence&,
                                                                                     const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CDF, py::sequence>(const std::string&,
                                                                                     const py::sequence&,
                                                                                     const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_PVAL, py::sequence>(const std::string&,
                                                                                      const py::sequence&,
                                                                                      const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_CRIT, py::sequence>(const std::string&,
                                                                                      const py::sequence&,
                                                                                      const py::object&);
template GretlMatrixPtr matrix_functions_wrapper<GretlFunIndex::F_INVCDF, py::sequence>(const std::string&,
                                                                                        const py::sequence&,
                                                                                        const py::object&);

template <GretlFunIndex FI>
GretlMatrixPtr matrix_cov_corr(const py::array& X, int dfcorr)
{
    //
    // here we perform matrix-based covariance/correlation analysis
    // this is an interface to gretl_covariance_matrix()
    //
    gretl_matrix_ptr mat{nullptr}; // gretl matrix we pass to libgretl
    gretl_matrix_ptr res{nullptr};
    NumPyArrayView arr_view;
    int err = 0;

    // we extract X matrix
    NumPyArray_extract(X, arr_view);
    if (arr_view.cols < 2)
        handle_gretl_error(E_TOOFEW);

    // we fill-up 'mat'
    mat.reset(gretl_matrix_alloc(arr_view.rows, arr_view.cols));
    if (!mat)
        handle_gretl_error(E_ALLOC);
    NumPyArray_to_gretl_storage<gretl_matrix>(arr_view, mat.get());

    // we do the job
    if constexpr (FI == GretlFunIndex::F_MCOV) {
        res.reset(gretl_covariance_matrix(mat.get(), 0, dfcorr, &err));
    } else if constexpr (FI == GretlFunIndex::F_MCORR) {
        res.reset(gretl_covariance_matrix(mat.get(), 1, 1, &err));
    } else {
        static_assert(always_false<std::integral_constant<GretlFunIndex, FI>>,
                      "matrix_cov_corr: unknown GretlFunIndex value");
    }
    if (err)
        handle_gretl_error(err);

    return std::make_shared<GretlMatrix>(res.release(), false);
}
template GretlMatrixPtr matrix_cov_corr<GretlFunIndex::F_MCOV>(const py::array&, int);
template GretlMatrixPtr matrix_cov_corr<GretlFunIndex::F_MCORR>(const py::array&, int);

template <GretlFunIndex FI>
GretlMatrixPtr matrix_cov_corr(const GretlMatrixPtr& X, int dfcorr)
{
    //
    // here we perform matrix-based covariance/correlation analysis
    // this is an interface to gretl_covariance_matrix()
    //
    gretl_matrix_ptr mat{nullptr};
    int err = 0;

    // we do the job
    if constexpr (FI == GretlFunIndex::F_MCOV) {
        mat.reset(gretl_covariance_matrix(X->get_ptr(), 0, dfcorr, &err));
    } else if constexpr (FI == GretlFunIndex::F_MCORR) {
        mat.reset(gretl_covariance_matrix(X->get_ptr(), 1, 1, &err));
    } else {
        static_assert(always_false<std::integral_constant<GretlFunIndex, FI>>,
                      "matrix_cov_corr: unknown GretlFunIndex value");
    }
    if (err)
        handle_gretl_error(err);

    return std::make_shared<GretlMatrix>(mat.release(), false);
}
template GretlMatrixPtr matrix_cov_corr<GretlFunIndex::F_MCOV>(const GretlMatrixPtr&, int);
template GretlMatrixPtr matrix_cov_corr<GretlFunIndex::F_MCORR>(const GretlMatrixPtr&, int);

void do_gretl_delete_variables(const std::string& varname, const py::kwargs& kwargs, bool print)
{
    //
    // function mimics libgretl's 'delete' command
    // note: not all options are available!!!
    //
    GretlDatasetPtr dataset = nullptr;
    gretl_list_ptr var_list{nullptr};
    std::string type_to_delete = "";   // type for bulk deletion
    std::vector<std::string> to_erase; // variables to be erased after bulk deletion
    gretlopt opt = OPT_NONE;
    int renumber = 0;
    int err = 0;

    // we check if we don't deal with a package
    if (!varname.empty() && GretlPackage::package_loaded(varname))
        throw std::invalid_argument("in gretl4py, the 'delete' function does not work with packages");

    if (py::len(kwargs) > 0) {
        opt = unpack_kwargs_command<DELEET>(dataset, kwargs);
        if (kwargs.contains("type"))
            type_to_delete = kwargs["type"].cast<std::string>();
    } else {
        // if we don't have kwargs, we must assign GD manually
        dataset = GretlDataset::default_dataset();
    }

    // we correctly deal with no arguments passed
    if (varname.empty() && !(opt & OPT_T))
        handle_gretl_error(E_ARGS);

    // we look for variables in GD _only_ if there is no uservar
    const bool is_uservar = !varname.empty() && get_user_var_by_name(varname.c_str()) != nullptr;
    if (!varname.empty() && !is_uservar && dataset)
        var_list = dataset->gretllist(varname);
    DATASET* dset = dataset ? dataset->dset : nullptr;

    // we do the job
    if (opt & OPT_T) {
        for (const auto& name : user_vars) {
            if (!err && (gretl_type_get_name(user_var_get_type_by_name(name.c_str())) == type_to_delete))
                to_erase.push_back(name);
        }
        err = gretl_delete_variables(nullptr, nullptr, opt, dset, nullptr, global_printer.prn_ptr());
    } else {
        if (!var_list && !dataset && !is_uservar)
            throw std::invalid_argument("'" + varname + "': series does not exist");
        err = gretl_delete_variables(var_list.get(),
                                     var_list ? nullptr : varname.c_str(),
                                     opt,
                                     dset,
                                     var_list ? &renumber : nullptr,
                                     global_printer.prn_ptr());
    }
    if (print)
        global_printer.print();
    if (err)
        handle_gretl_error(err);

    // finally we erase uservar from registry
    if (opt & OPT_T) {
        for (const auto& name : to_erase) {
            user_vars.erase(name);
        }
    } else {
        if (user_vars.find(varname) != user_vars.end())
            user_vars.erase(varname);
    }
}

template <GretlObjType OBJ_TYPE>
py::object do_get_accessor(const std::string& name, GretlDatasetPtr dataset, void* model)
{
    //
    // here we get accessor in the context of OBJ_TYPE, dataset, and model
    //
    int err = 0;
    auto res = gretl_generate_gretl_object(name.c_str(), err, OBJ_TYPE, dataset ? dataset->dset : nullptr, model);

    if (err)
        handle_gretl_error(err);

    return variant_to_pyobject(std::move(*res));
}
template py::object do_get_accessor<GRETL_OBJ_ANY>(const std::string&, GretlDatasetPtr, void*);
template py::object do_get_accessor<GRETL_OBJ_DSET>(const std::string&, GretlDatasetPtr, void*);
template py::object do_get_accessor<GRETL_OBJ_EQN>(const std::string&, GretlDatasetPtr, void*);
template py::object do_get_accessor<GRETL_OBJ_VAR>(const std::string&, GretlDatasetPtr, void*);
template py::object do_get_accessor<GRETL_OBJ_SYS>(const std::string&, GretlDatasetPtr, void*);

// general interface to gretl's 'genr' command
void genr(const std::string& formula, GretlDatasetPtr data)
{
    // GretlType genr_get_last_output_type (void);
    gretl_generate<GRETL_TYPE_ANY>(formula, data ? data : GretlDataset::default_dataset());
}

// T = { py::array ; int ; double ; std::string , GretlMatrix, GRETL_TYPE_BUNDLE, py::list }
template <typename T>
void genr(const std::string& name, const T& value)
{
    GretlType uv_type = GRETL_TYPE_NONE;
    void* uv_ptr = nullptr;
    int err = 0;

    if constexpr (std::is_same_v<T, py::array>) {
        uv_type = GRETL_TYPE_MATRIX;
        uv_ptr = static_cast<gretl_matrix*>(nullptr);
        NumPyArrayView view;

        NumPyArray_extract(value, view);
        uv_ptr = gretl_matrix_alloc(view.rows, view.cols);

        if (uv_ptr == nullptr)
            handle_gretl_error(E_ALLOC);
        NumPyArray_to_gretl_storage<gretl_matrix>(view, static_cast<gretl_matrix*>(uv_ptr));
    } else if constexpr (std::is_same_v<T, GretlMatrix>) {
        uv_type = GRETL_TYPE_MATRIX;
        uv_ptr = static_cast<gretl_matrix*>(gretl_matrix_copy(value.get_ptr()));

        if (uv_ptr == nullptr)
            handle_gretl_error(E_ALLOC);
    } else if constexpr (std::is_same_v<T, double> || std::is_same_v<T, int>) {
        uv_type = GRETL_TYPE_DOUBLE;
        uv_ptr = std::malloc(sizeof(double));

        if (uv_ptr == nullptr)
            handle_gretl_error(E_ALLOC);
        *static_cast<double*>(uv_ptr) = static_cast<double>(value);
    } else if constexpr (std::is_same_v<T, std::string>) {
        uv_type = GRETL_TYPE_STRING;
        uv_ptr = std::malloc(value.size() + 1);

        if (uv_ptr == nullptr)
            handle_gretl_error(E_ALLOC);
        std::strcpy(static_cast<char*>(uv_ptr), value.c_str());
    } else if constexpr (std::is_same_v<T, GretlBundle>) {
        uv_type = GRETL_TYPE_BUNDLE;
        uv_ptr = static_cast<gretl_bundle*>(gretl_bundle_copy(value.get_ptr(), &err));

        if (err)
            handle_gretl_error(err);
    } else if constexpr (std::is_same_v<T, py::list>) {
        // Register the array using its specific element type.
        gretl_array_ptr array = python_list_to_gretl_array(value);
        uv_type = gretl_array_get_type(array.get());

        uv_ptr = array.release();
    } else {
        static_assert(always_false<T>, "genr(): unknown type");
    }

    // we finally register variable
    err = user_var_add(name.c_str(), uv_type, uv_ptr);
    if (err) {
        // Registration failed: ownership was not transferred to libgretl.
        GretlResourceDeleter{uv_type}(uv_ptr);
        handle_gretl_error(err);
    }
    user_vars.insert(name);
}
template void genr<py::array>(const std::string&, const py::array&);
template void genr<int>(const std::string&, const int&);
template void genr<double>(const std::string&, const double&);
template void genr<std::string>(const std::string&, const std::string&);
template void genr<GretlMatrix>(const std::string&, const GretlMatrix&);
template void genr<GretlBundle>(const std::string&, const GretlBundle&);
template void genr<py::list>(const std::string&, const py::list&);

py::object get_uservar(const std::string& varname)
{
    //
    // we grab (i.e. steal) uservar from stack (by name)
    //
    user_var* uvar = get_user_var_by_name(varname.c_str());

    if (!uvar)
        handle_gretl_error(E_UNKVAR);
    GretlType type = user_var_get_type(uvar);

    // we only deal with supported types
    switch (type) {
        case GRETL_TYPE_INT:
        case GRETL_TYPE_DOUBLE:
        case GRETL_TYPE_STRING:
        case GRETL_TYPE_MATRIX:
        case GRETL_TYPE_BUNDLE:
        case GRETL_TYPE_ARRAY:
        case GRETL_TYPE_MATRICES:
        case GRETL_TYPE_STRINGS:
        case GRETL_TYPE_BUNDLES:
        case GRETL_TYPE_SERIES:
        case GRETL_TYPE_LIST:
            break;
        default:
            throw std::runtime_error(std::string("Unsupported user variable type: ") + gretl_type_get_name(type));
    }
    auto dataset = GretlDataset::default_dataset();
    void* raw = user_var_unstack_value(uvar);
    int err = 0;

    user_vars.erase(varname);
    auto res = convert_GretlType_to_GretlTypes<true>(type, raw, dataset ? dataset->dset->n : 0, err);
    if (err)
        handle_gretl_error(err);

    return variant_to_pyobject(std::move(*res));
}

[[noreturn]] void handle_gretl_error(int err, const std::string& ext_msg, const std::string& ext_msg_desc)
{
    //
    // handle libgretl errors
    // ext_msg: additional information to be appended (e.g. file name)
    // ext_msg2: additional description for ext_msg
    // note: arg_errors is not complete!!!
    //
    static const std::unordered_set<int> arg_errors{E_ARGS, E_INVARG, E_UNKVAR, E_TOOFEW};

    const char* msg_src = errmsg_get_with_default(err);
    std::string msg = msg_src ? msg_src : "unknown error";

    auto build_msg = [&msg, &ext_msg, &ext_msg_desc](void) -> void
    {
        if (!ext_msg.empty())
            msg.append(" for '").append(ext_msg).append("'");
        if (!ext_msg_desc.empty())
            msg.append(": ").append(ext_msg_desc);
    };

    gretl_error_clear();

    if (err == E_ALLOC)
        throw std::bad_alloc();
    if (err == E_FOPEN)
        throw file_not_found(msg + ": " + ext_msg);
    if (err == E_BOUNDS) {
        build_msg();
        throw py::index_error(msg);
    }
    if (err == 1)
        throw std::invalid_argument(ext_msg); // special case, used for corr()
    if (arg_errors.count(err)) {
        build_msg();
        throw std::invalid_argument(msg);
    }
    throw std::runtime_error(msg);
}

void gretl_valid_long_opt(
    gretlopt& opt, GretlCmdIndex ci, const std::string& key, const py::handle& val, const char* ext_val)
{
    // should be a regular gretl option: check its validity in
    // the context of @ci
    // note: ext_val is to bypass kwargs and to force setting a given option
    gretlopt opt_local = OPT_NONE;
    OptStatus status;

    if (!is_pystr(val) && !is_pyint(val) && !is_pyfloat(val) && !is_pybool(val) && !ext_val)
        throw std::invalid_argument("unsupported option parameter type for " + key);

    if (std::strchr(key.c_str(), '_')) {
        std::string tmp(key);

        gretl_charsub(tmp.data(), '_', '-');
        opt_local = valid_long_opt(ci, tmp.c_str(), &status);
    } else {
        opt_local = valid_long_opt(ci, key.c_str(), &status);
    }
    if (opt_local == OPT_NONE)
        throw std::invalid_argument("invalid option flag: " + key);

    if (status == OPT_NO_PARM) {
        // no parameter wanted, but we'll accept a boolean
        if (!ext_val && !is_bool_kwarg(val))
            return;
    } else if (!ext_val && is_pybool(val)) {
        // a boolean enables or disables an option without supplying
        // an optional string parameter
        if (!val.cast<bool>())
            return;
        if (status == OPT_NEEDS_PARM)
            throw std::invalid_argument("option requires a parameter: " + key);
    } else {
        // an option parameter is accepted, perhaps required
        if (ext_val) {
            push_option_param(ci, opt_local, gretl_strdup(ext_val));
        } else {
            push_option_param(ci, opt_local, gretl_strdup(std::string(py::str(val)).c_str()));
        }
    }

    // finally transfer the option
    SET_OPT(opt, opt_local);
}

bool unpack_kwargs_test(
    gretlopt& opt, const std::string& type, const py::kwargs& kwargs, int& order, GretlPlot* plotter)
{
    //
    // we setup test options
    // order: for autocorrelation or arch test (may change in future)
    // we return true/false if results printing wanted
    //
    GretlCmdIndex ci = MODTEST;
    gretlopt print_opt = OPT_NONE; // to check if silent/quiet was given (any bit set means we do not print output)

    // we set basic opt for given test
    opt = OPT_NONE;
    if (type == "add") {
        ci = ADD;
    } else if (type == "adf") {
        ci = ADF;
    } else if (type == "arch") {
        opt = OPT_H;
    } else if (type == "autocorr") {
        opt = OPT_A;
    } else if (type == "bds") {
        ci = BDS;
    } else if (type == "bkw") {
        ci = BKW;
    } else if (type == "breusch-pagan") {
        opt = OPT_B;
    } else if (type == "chow") {
        ci = CHOW;
    } else if (type == "coeffsum") {
        ci = COEFFSUM;
    } else if (type == "coint") {
        ci = COINT;
    } else if (type == "comfac") {
        opt = OPT_C;
    } else if (type == "corrgm") {
        ci = CORRGM;
    } else if (type == "cusum") {
        ci = CUSUM;
    } else if (type == "fractint") {
        ci = FRACTINT;
    } else if (type == "difftest") {
        ci = DIFFTEST;
    } else if (type == "johansen") {
        ci = COINT2;
    } else if (type == "kpss") {
        ci = KPSS;
    } else if (type == "leverage") {
        ci = LEVERAGE;
    } else if (type == "levinlin") {
        ci = LEVINLIN;
    } else if (type == "logs") {
        opt = OPT_L;
    } else if (type == "meantest") {
        ci = MEANTEST;
    } else if (type == "normality") {
        opt = OPT_N;
    } else if (type == "normtest") {
        ci = NORMTEST;
    } else if (type == "omit") {
        ci = OMIT;
    } else if (type == "panel") {
        opt = OPT_P;
    } else if (type == "panspec") {
        ci = PANSPEC;
    } else if (type == "qlrtest") {
        ci = QLRTEST;
    } else if (type == "reset") {
        ci = RESET;
    } else if (type == "restrict") {
        ci = RESTRICT;
    } else if (type == "runs") {
        ci = RUNS;
    } else if (type == "squares") {
        opt = OPT_S;
    } else if (type == "white") {
        opt = OPT_W;
    } else if (type == "white-nocross") {
        opt = OPT_X;
    } else if (type == "vartest") {
        ci = VARTEST;
    } else if (type == "vif") {
        ci = VIF;
    } else if (type == "xdepend") {
        opt = OPT_D;
    } else {
        throw std::invalid_argument("unknown test");
    }

    // now we loop over kwargs;
    for (auto& item : kwargs) {
        if (!is_pystr(item.first))
            throw std::invalid_argument("option key must be a string");
        const std::string& key = item.first.cast<std::string>();

        if (key == "order") {
            if (!is_pyint(item.second))
                throw std::invalid_argument("'order' takes integers only");
            order = item.second.cast<int>();
            continue;
        } else if (key == "order_m" && type == "levinlin") {
            // special case: we must do something with it later
            continue;
        } else if (key == "silent" || key == "quiet") {
            gretl_valid_long_opt(print_opt, ci, key, item.second);
            continue;
        } else if (key == "plot" && is_pystr(item.second)) {
            if (!plotter)
                throw std::logic_error("no plotter available");
            const std::string val = item.second.cast<std::string>();

            if (val == "display") {
                gretl_valid_long_opt(opt, ci, key, py::handle(), plotter->filename().c_str());
            } else {
                gretl_valid_long_opt(opt, ci, key, item.second);
                if (val != "none")
                    plotter->store(val);
            }
        } else {
            gretl_valid_long_opt(opt, ci, key, item.second);
        }
    }

    // we force --plot=none for tests
    /*if (type == "cusum" || type == "leverage" || type == "qlrtest" || type == "corrgm") {
        SET_OPT(opt, OPT_U);
        gretl_valid_long_opt(opt, ci, "plot", py::handle(), "none");
    }*/

    return print_opt == OPT_NONE; // no bits set means we printout results
}

GretlTypesPtr gretl_generate_gretl_object(const char* s, int& err, GretlObjType obj_type, DATASET* dset, void* model)
{
    //
    // we grab object from libgretl stack
    //
    GretlTypesPtr res;                   // gretl4py type
    GretlType t = GRETL_TYPE_NONE;       // libgretl type
    gretl_dataset_ptr dset_ptr{nullptr}; // used when dset == nullptr
    void* resp;

    // we allocate dset if we didn't get one
    if (dset == nullptr) {
        dset_ptr.reset(datainfo_new());
        dset = dset_ptr.get();
    }

    // we grab object from stack (note: if model was passed we use it)
    if (model != nullptr)
        set_genr_model(model, obj_type);
    resp = generate_gretl_object(s, dset, &t, &err);
    if (model != nullptr)
        unset_genr_model();
    if (!err)
        res = convert_GretlType_to_GretlTypes<true>(t, resp, dset->n, err);
    if (err)
        handle_gretl_error(err);

    return res;
}

template <GretlType GR_TYPE>
void gretl_generate(const std::string& formula, GretlDatasetPtr dataset, const std::string& name)
{
    //
    // General interface to libgretl's generate()
    // create a gretl object of GR_TYPE according to @name and @formula
    // in the context of @GD
    // Note: if 'name' is empty, 'formula' must contain the full definition
    //
    std::string varname;
    int err = 0;

    if (!dataset)
        dataset = GretlDataset::default_dataset();
    if constexpr (GR_TYPE == GRETL_TYPE_LIST || GR_TYPE == GRETL_TYPE_SERIES) {
        if (!dataset)
            handle_gretl_error(E_NODATA);
    }

    // determine whether to use an explicit name or parse it from formula
    if (name.empty()) {
        err = generate(formula.c_str(), dataset ? dataset->dset : nullptr, GR_TYPE, OPT_NONE, global_printer.prn_ptr());
        if constexpr (GR_TYPE != GRETL_TYPE_SERIES) {
            varname = extract_varname(formula);
        }
    } else {
        const std::string expr = name + "=" + formula;

        err = generate(expr.c_str(), dataset ? dataset->dset : nullptr, GR_TYPE, OPT_NONE, global_printer.prn_ptr());
        if constexpr (GR_TYPE != GRETL_TYPE_SERIES) {
            varname = name;
        }
    }
    if (err)
        handle_gretl_error(err);

    // register user-defined variable name (if applicable)
    if constexpr (GR_TYPE != GRETL_TYPE_SERIES) {
        if (!varname.empty() && varname.find_first_of(".[") == std::string::npos)
            user_vars.insert(varname);
    }

    global_printer.print();
}
template void gretl_generate<GRETL_TYPE_ANY>(const std::string&, GretlDatasetPtr, const std::string&);
template void gretl_generate<GRETL_TYPE_LIST>(const std::string&, GretlDatasetPtr, const std::string&);
template void gretl_generate<GRETL_TYPE_SERIES>(const std::string&, GretlDatasetPtr, const std::string&);

GretlBundlePtr kmeans(const GretlMatrix& X, int centers, const GretlBundlePtr opts)
{
    //
    // here we perform kmeans analysis for fixed number of clusters
    //
    int err = 0;
    // A matrix-based call does not need a dataset.
    gretl_bundle_ptr raw{gretl_kmeans(X.get_ptr(),
                                      nullptr,
                                      centers,
                                      nullptr,
                                      opts ? opts->get_ptr() : nullptr,
                                      nullptr,
                                      global_printer.prn_ptr(),
                                      &err)};

    if (err)
        handle_gretl_error(err);

    auto res = std::make_shared<GretlBundle>(raw.get(), false);
    raw.release();
    return res;
}

GretlBundlePtr kmeans(const GretlMatrix& X, const GretlMatrix& centers, const GretlBundlePtr opts)
{
    //
    // here we perform kmeans analysis for k initial centroids
    //
    int err = 0;
    gretl_bundle_ptr raw{gretl_kmeans(X.get_ptr(),
                                      nullptr,
                                      0,
                                      centers.get_ptr(),
                                      opts ? opts->get_ptr() : nullptr,
                                      nullptr,
                                      global_printer.prn_ptr(),
                                      &err)};

    if (err)
        handle_gretl_error(err);

    auto res = std::make_shared<GretlBundle>(raw.get(), false);
    raw.release();
    return res;
}

GretlMatrixPtr do_get_tdisagg_matrix(py::object Y, int s, const py::kwargs& kwargs, GretlDatasetPtr dataset)
{
    //
    // interface to libgretl's get_tdisagg_matrix apparatus
    // note: this code is based on geneval.c
    //
    gretl_list_ptr ylist{nullptr}, xlist{nullptr};
    GretlBundlePtr opts{nullptr}, results{nullptr};
    tdisagg_info tdi = {0};
    auto data = dataset ? dataset : GretlDataset::default_dataset();
    int err = 0;

    // lambda for seting X as list
    auto set_xlist = [&xlist, &tdi, &data](void) -> void
    {
        tdi.xlist = xlist.get();
        if (gretl_is_midas_list(xlist.get(), data->dset))
            tdi.xmidas = 1;
    };

    // at first we evaluate Y
    if (is_pygretlmatrix(Y)) {
        tdi.Y = Y.cast<GretlMatrixPtr>()->get_ptr();
    } else if (is_pystr(Y)) {
        if (!data)
            handle_gretl_error(E_NODATA);
        tdi.ynum = data->get_series_id(Y.cast<std::string>());
        tdi.yval = data->dset->Z[tdi.ynum];
    } else if (is_pylist(Y)) {
        if (!data)
            handle_gretl_error(E_NODATA);
        ylist = data->gretllist(Y.cast<py::list>());
        tdi.ylist = ylist.get();
    } else {
        std::string msg = "should be gretl.Matrix or string or list, is: ";
        msg.append(get_pyobject_type(Y));
        handle_gretl_error(E_INVARG, "Y", msg);
    }

    // now we evaluate optional parameters
    for (auto& item : kwargs) {
        if (!is_pystr(item.first))
            throw std::invalid_argument("option key must be a string");
        const std::string& key = item.first.cast<std::string>();

        if (key == "X") {
            auto X = item.second;

            if (is_pygretlmatrix(X)) {
                tdi.X = X.cast<GretlMatrixPtr>()->get_ptr();
                if (is_pygretlmatrix(Y))
                    data = nullptr;
            } else if (is_pystr(X)) {
                if (!data)
                    handle_gretl_error(E_NODATA);

                // at first we try single series, if fails we try X as list
                auto x_str = X.cast<std::string>();
                auto var_id = data->get_series_id(x_str, false);

                if (var_id > 0) {
                    tdi.xnum = var_id;
                    tdi.xval = data->dset->Z[var_id];
                } else {
                    xlist = data->gretllist(x_str);
                    set_xlist();
                }
            } else if (is_pylist(X)) {
                if (!data)
                    handle_gretl_error(E_NODATA);
                xlist = data->gretllist(X.cast<py::list>());
                set_xlist();
            } else if (X.is_none()) {
                ;
            } else {
                std::string msg = "should be gretl.Matrix or string or list, is: ";
                msg.append(get_pyobject_type(X));
                handle_gretl_error(E_INVARG, "X", msg);
            }
        } else if (key == "opts") {
            auto opts_handle = item.second;

            if (!is_pygretlbundle(opts_handle)) {
                std::string msg = "should be a gretl.Bundle, is: ";
                msg.append(get_pyobject_type(opts_handle));
                handle_gretl_error(E_INVARG, "opts", msg);
            }
            opts = opts_handle.cast<GretlBundlePtr>();
        } else if (key == "results") {
            auto results_handle = item.second;

            if (!is_pygretlbundle(results_handle)) {
                std::string msg = "should be n gretl.Bundle, is: ";
                msg.append(get_pyobject_type(results_handle));
                handle_gretl_error(E_INVARG, "results", msg);
            }
            results = results_handle.cast<GretlBundlePtr>();
        } else {
            throw std::invalid_argument("unknown parameter '" + key + "'");
        }
    }

    // we do the job
    tdi.efac = s;
    tdi.targ = GRETL_TYPE_MATRIX;
    auto m = get_tdisagg_matrix(&tdi,
                                data ? data->dset : nullptr,
                                opts ? opts->get_ptr() : nullptr,
                                results ? results->get_ptr() : nullptr,
                                global_printer.prn_ptr(),
                                &err);
    if (err)
        handle_gretl_error(err);
    global_printer.print();

    return std::make_shared<GretlMatrix>(m, false);
}

GretlMatrixPtr do_kpsscrit(int T, bool trend)
{
    //
    // interface to libgretl's kpsscrit()
    //
    int err = 0;
    auto res = std::make_shared<GretlMatrix>(kpss_critvals(T, trend, &err), false);

    if (err)
        handle_gretl_error(err);

    return res;
}

template <GretlCmdIndex CI, typename T>
py::object do_execute_plot_call(const T& varlist,
                                const GretlDatasetPtr dataset,
                                const std::string& literal,
                                const py::kwargs& kwargs)
{
    //
    // general interface to libgretl plotting apparatus
    // based on execute_plot_call() from interact.c
    // in addition, RMPLOT is handled here as well
    // NOTE: by definition, we do not handle matrix operations here (via matrix_command_driver())
    //
    GretlPlot plotter;
    TemporaryUserVar uv_tmp;
    gretl_list_ptr gretl_list{nullptr};
    std::nullptr_t fake_dataset = nullptr; // NOTE: we do not pass dataset to unpack_kwargs_command!!!
    auto clean_kwargs = copy_dict_or_kwargs<py::kwargs>(kwargs);
    int err = 0;

    // we construct list of variables
    if (varlist.empty())
        handle_gretl_error(E_NOVARS);
    if constexpr (is_gretllist_arg_v<T>) {
        gretl_list = dataset->gretllist(varlist);
    } else {
        static_assert(always_false<T>, "do_plot(): unsupported type");
    }

    if constexpr (CI == GNUPLOT) {
        // Register temporary bundles for graphical bands.
        if (clean_kwargs.contains("band"))
            plotter.add_band(uv_tmp, clean_kwargs);
        if (clean_kwargs.contains("bands"))
            plotter.add_bands(uv_tmp, clean_kwargs);
    }

    // now we process options using 'clean_kwargs'
    gretlopt opt = unpack_kwargs_command<CI>(fake_dataset, clean_kwargs, &plotter);

    // we do the job
    if constexpr (CI == GNUPLOT) {
        if (opt & OPT_C) {
            err = xy_plot_with_control(gretl_list.get(), literal.c_str(), dataset->dset, opt);
        } else {
            err = gnuplot(gretl_list.get(), literal.c_str(), dataset->dset, opt);
        }
    } else if constexpr (CI == BXPLOT) {
        err = boxplots(gretl_list.get(), literal.c_str(), dataset->dset, opt);
    } else if constexpr (CI == HFPLOT) {
        err = hf_plot(gretl_list.get(), literal.c_str(), dataset->dset, opt);
    } else if constexpr (CI == PANPLOT) {
        err = cli_panel_plot(gretl_list.get(), literal.c_str(), dataset->dset, opt);
    } else if constexpr (CI == QQPLOT) {
        err = qq_plot(gretl_list.get(), dataset->dset, opt);
    } else if constexpr (CI == KDPLOT) {
        err = kd_plot(gretl_list.get(), dataset->dset, opt);
    } else if constexpr (CI == SCATTERS) {
        err = multi_plots(gretl_list.get(), dataset->dset, opt);
    } else if constexpr (CI == RMPLOT) {
        err = rmplot(gretl_list.get(), dataset->dset, opt, global_printer.prn_ptr());
    } else {
        static_assert(always_false<std::integral_constant<GretlCmdIndex, CI>>,
                      "do_execute_plot_call(): unsupported command");
    }
    if (err)
        handle_gretl_error(err);

    if constexpr (CI == RMPLOT) {
        global_printer.print();
    }

    return plotter.display();
}
template py::object do_execute_plot_call<GNUPLOT, std::string>(const std::string&,
                                                               GretlDatasetPtr,
                                                               const std::string&,
                                                               const py::kwargs&);
template py::object do_execute_plot_call<GNUPLOT, py::list>(const py::list&,
                                                            GretlDatasetPtr,
                                                            const std::string&,
                                                            const py::kwargs&);
template py::object do_execute_plot_call<BXPLOT, std::string>(const std::string&,
                                                              GretlDatasetPtr,
                                                              const std::string&,
                                                              const py::kwargs&);
template py::object do_execute_plot_call<BXPLOT, py::list>(const py::list&,
                                                           GretlDatasetPtr,
                                                           const std::string&,
                                                           const py::kwargs&);
template py::object do_execute_plot_call<HFPLOT, std::string>(const std::string&,
                                                              GretlDatasetPtr,
                                                              const std::string&,
                                                              const py::kwargs&);
template py::object do_execute_plot_call<HFPLOT, py::list>(const py::list&,
                                                           GretlDatasetPtr,
                                                           const std::string&,
                                                           const py::kwargs&);
template py::object do_execute_plot_call<PANPLOT, std::string>(const std::string&,
                                                               GretlDatasetPtr,
                                                               const std::string&,
                                                               const py::kwargs&);
template py::object do_execute_plot_call<PANPLOT, py::list>(const py::list&,
                                                            GretlDatasetPtr,
                                                            const std::string&,
                                                            const py::kwargs&);
template py::object do_execute_plot_call<QQPLOT, std::string>(const std::string&,
                                                              GretlDatasetPtr,
                                                              const std::string&,
                                                              const py::kwargs&);
template py::object do_execute_plot_call<QQPLOT, py::list>(const py::list&,
                                                           GretlDatasetPtr,
                                                           const std::string&,
                                                           const py::kwargs&);
template py::object do_execute_plot_call<KDPLOT, std::string>(const std::string&,
                                                              GretlDatasetPtr,
                                                              const std::string&,
                                                              const py::kwargs&);
template py::object do_execute_plot_call<KDPLOT, py::list>(const py::list&,
                                                           GretlDatasetPtr,
                                                           const std::string&,
                                                           const py::kwargs&);
template py::object do_execute_plot_call<SCATTERS, std::string>(const std::string&,
                                                                GretlDatasetPtr,
                                                                const std::string&,
                                                                const py::kwargs&);
template py::object do_execute_plot_call<SCATTERS, py::list>(const py::list&,
                                                             GretlDatasetPtr,
                                                             const std::string&,
                                                             const py::kwargs&);
template py::object do_execute_plot_call<RMPLOT, std::string>(const std::string&,
                                                              GretlDatasetPtr,
                                                              const std::string&,
                                                              const py::kwargs&);
