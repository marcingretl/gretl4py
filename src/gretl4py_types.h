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

#ifndef GRETL4PY_TYPES_H
#define GRETL4PY_TYPES_H

// Ensure pybind11 and libgretl are included wherever this header is used
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <gretl/libgretl.h>
extern "C" {
#include <gretl/uservar.h>
}
#include <iostream>

// Workaround for gettext redefinition
#undef gettext

namespace py = pybind11;

//////////////////////////////////////////////////
// smart pointers
//////////////////////////////////////////////////
// libgretl 'list' (i.e., *int)
struct GretlListDeleter
{
    void operator()(int* ptr) const noexcept
    {
#if defined(_WIN32)
        gretl_list_free(ptr);
#else
        std::free(ptr);
#endif
    }
};
using gretl_list_ptr = std::unique_ptr<int, GretlListDeleter>;

// standard double
struct GretlDoubleDeleter
{
    void operator()(double* ptr) const noexcept
    {
        std::free(ptr);
    }
};
using gretl_double_ptr = std::unique_ptr<double, GretlDoubleDeleter>;

// standard int
struct GretlIntDeleter
{
    void operator()(int* ptr) const noexcept
    {
        std::free(ptr);
    }
};
using gretl_int_ptr = std::unique_ptr<int, GretlIntDeleter>;

// gretl_matrix
struct GretlMatrixDeleter
{
    void operator()(gretl_matrix* ptr) const noexcept
    {
        gretl_matrix_free(ptr);
    }
};
using gretl_matrix_ptr = std::unique_ptr<gretl_matrix, GretlMatrixDeleter>;

// libgretl Vmatrix
struct GretlVMatrixDeleter
{
    void operator()(VMatrix* ptr) const noexcept
    {
        free_vmatrix(ptr);
    }
};
using VMatrix_ptr = std::unique_ptr<VMatrix, GretlVMatrixDeleter>;

// GLib char
struct GretlGcharDeleter
{
    void operator()(gchar* ptr) const noexcept
    {
        g_free(ptr);
    }
};
using gretl_gchar_ptr = std::unique_ptr<gchar, GretlGcharDeleter>;

// standard char*
struct GretlcharDeleter
{
    void operator()(char* ptr) const noexcept
    {
        std::free(ptr);
    }
};
using gretl_char_ptr = std::unique_ptr<char, GretlcharDeleter>;

// standard char** with known number of elements
struct StringsArrayDeleter
{
    int nstrs = 0; // number of strings in array

    void operator()(char** ptr) const noexcept
    {
        if (nstrs > 0)
            strings_array_free(ptr, nstrs);
    }
};
using strings_array_ptr = std::unique_ptr<char*, StringsArrayDeleter>;

// gretl_bundle
struct GretlBundleDeleter
{
    void operator()(gretl_bundle* ptr) const noexcept
    {
        gretl_bundle_destroy(ptr);
    }
};
using gretl_bundle_ptr = std::unique_ptr<gretl_bundle, GretlBundleDeleter>;

// gretl_array
struct GretlArrayDeleter
{
    void operator()(gretl_array* ptr) const noexcept
    {
        gretl_array_destroy(ptr);
    }
};
using gretl_array_ptr = std::unique_ptr<gretl_array, GretlArrayDeleter>;

// DATASET
struct GretlDATASETDeleter
{
    void operator()(DATASET* ptr) const noexcept
    {
        destroy_dataset(ptr);
    }
};
using gretl_dataset_ptr = std::unique_ptr<DATASET, GretlDATASETDeleter>;

// function results deleter
struct GretlResourceDeleter
{
    GretlType type = GRETL_TYPE_NONE;

    void operator()(void* ptr) const noexcept
    {
        if (!ptr)
            return;

        switch (type) {
            case GRETL_TYPE_MATRIX:
                gretl_matrix_free(static_cast<gretl_matrix*>(ptr));
                break;
            case GRETL_TYPE_BUNDLE:
                gretl_bundle_destroy(static_cast<gretl_bundle*>(ptr));
                break;
            case GRETL_TYPE_STRING:
                std::free(static_cast<char*>(ptr));
                break;
            case GRETL_TYPE_SERIES:
                std::free(static_cast<double*>(ptr));
                break;
            case GRETL_TYPE_MATRICES:
            case GRETL_TYPE_STRINGS:
            case GRETL_TYPE_BUNDLES:
            case GRETL_TYPE_ARRAYS:
            case GRETL_TYPE_LISTS:
            case GRETL_TYPE_ARRAY:
                gretl_array_destroy(static_cast<gretl_array*>(ptr));
                break;
            case GRETL_TYPE_DOUBLE:
            case GRETL_TYPE_LIST:
                // not owned here
                break;
            default:
                std::cerr << "GretlResourceDeleter: unsupported type" << std::endl;
        }
    }
};
using GretlResourcePtr = std::unique_ptr<void, GretlResourceDeleter>;

// gretl4py classes
class GretlDataset;
using GretlDatasetPtr = std::shared_ptr<GretlDataset>;

class GretlBundle;
using GretlBundlePtr = std::shared_ptr<GretlBundle>;

class GretlModel;
using GretlModelPtr = std::unique_ptr<GretlModel>;

class GretlPackage;
using GretlPackagePtr = std::shared_ptr<GretlPackage>;

class GretlMatrix;
using GretlMatrixPtr = std::shared_ptr<GretlMatrix>;

class GretlPlot;

//////////////////////////////////////////////////
// types
//////////////////////////////////////////////////
using DNumPyArrayFC =
    py::array_t<double, py::array::f_style>; // double contiguous column-major (fortran) NumPy array (F_CONTIGUOUS)

using DNumPyArrayZ =
    py::array_t<std::complex<double>, py::array::f_style>; // complex column-major (fortran) NumPy array (F_CONTIGUOUS)

using GretlTypes = std::variant<int,
                                double,
                                std::string,
                                DNumPyArrayFC,
                                DNumPyArrayZ,
                                py::dict,
                                py::list,
                                GretlBundlePtr,
                                GretlMatrixPtr,
                                py::none>;

using GretlTypesPtr = std::unique_ptr<GretlTypes>;

using c_str_array = const char* const*;

template <typename T>
using MatrixData = std::vector<std::vector<T>>; // for py::list to STL conversion

struct NumPyArrayView
{
    void* data = nullptr;   // untyped pointer
    py::dtype dtype;        // numpy dtype info
    py::array base_array;   // holds ownership
    bool is_double = false; // for fast path
    bool is_complex = false;
    bool NumPyArrayFC = false;
    int rows = 0;
    int cols = 0;
    // note strides in elements (not bytes!)
    ssize_t row_stride = 0;
    ssize_t col_stride = 0;
};

struct PythonArgInfo
{
    py::handle obj; // borrowed reference
    GretlType gtype;
    std::string pytype;         // human readable name of type
    std::vector<ssize_t> shape; // for arrays/lists/tuples
    bool valid = true;          // if we deal with valid object (in terms of gretl4py)
};

// struct for holding results returned by functions from contributed packages
struct GretlPackageRes
{
private:
    GretlResourcePtr ptr = {nullptr, GretlResourceDeleter{GRETL_TYPE_NONE}};

public:
    void* raw_ptr = nullptr;          // pointer to returned value
    GretlType type = GRETL_TYPE_NONE; // type of returned object
    int n = 0;                        // GRETL_TYPE_SERIES special case: length

    void set_type(GretlType t)
    {
        type = t;
    }

    void* get(void) const
    {
        return raw_ptr;
    }

    void** out_ptr(void)
    {
        return &raw_ptr;
    }

    void transfer_ownership(void)
    {
        ptr = GretlResourcePtr(raw_ptr, GretlResourceDeleter{type});
    }
};

// struct used to render Python's slice into libgretl's slicing expression
struct GretlSlice
{
    std::string startobs;
    std::string endobs;
    std::string slice_str;
    py::dict opts;
};

// Automatically unregister temporary libgretl user variables.
// NOTE: The class is implemented in gretl_calls.cpp
struct TemporaryUserVar
{
private:
    // user_var
    struct GretlTemporaryUserVarDeleter
    {
        void operator()(user_var* ptr) const noexcept
        {
            if (ptr)
                (void)user_var_unstack_value(ptr);
        }
    };
    using gretl_temporary_user_var_ptr = std::unique_ptr<user_var, GretlTemporaryUserVarDeleter>;

    std::vector<gretl_temporary_user_var_ptr> borrowed_; // borrowed libgretl variables, unregistered automatically

public:
    std::vector<std::string> names;

    TemporaryUserVar(void) = default;
    TemporaryUserVar(const TemporaryUserVar&) = delete;
    TemporaryUserVar& operator=(const TemporaryUserVar&) = delete;

    ~TemporaryUserVar(void) noexcept;

    template <typename T>
    [[nodiscard]] std::string register_user_var(const T& obj); // returns name of currently handled variable
};

// this enum is to mimic enum(s) from genparse.h
enum class GretlFunIndex { F_PDF, F_PVAL, F_CDF, F_INVCDF, F_CRIT, F_MCOV, F_MCORR };

// this enum is to enumerate matrix operations
enum class GretlMatrixAlgOperations {
    MATMUL,
    TRUEDIV,
    ITRUEDIV,
    ADD,
    SUB,
    IADD,
    ISUB,
    MUL,
    IMUL,
    POW,
    IPOW,
    EQ,
    NE,
    LT,
    LE,
    GT,
    GE
};

//////////////////////////////////////////////////
// tools
//////////////////////////////////////////////////
template <typename>
inline constexpr bool always_false = false;

#endif // GRETL4PY_TYPES_H
