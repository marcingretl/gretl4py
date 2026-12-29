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

#ifndef GRETL4PY_PROCESS_H
#define GRETL4PY_PROCESS_H

#include <cstddef>
#include <filesystem>
#include <string>
#include <vector>

struct ProcessResult {
    int exit_code = -1;        // child's exit status; -1 if it was terminated by a signal / abnormally
    std::string output_text;   // captured output (at most kMaxCapturedOutput bytes)
};

// Runs args[0] with the remaining elements as its arguments and waits for it to finish.
//
// * No shell is involved: every element is passed to the program as exactly one argument,
//   so quotes, spaces, '$', '%', backticks etc. in paths are plain data (no quoting, no injection).
// * args[0] must be the full path of the executable (PATH is not searched).
// * stdin is connected to the null device; stderr is captured.
// * stdout is discarded unless merge_stdout is true, in which case both streams share one pipe.
// * Throws std::runtime_error if the process cannot be started; a non-zero exit code is NOT an error here.
//
// Arguments are std::filesystem::path on purpose: the native representation is used on every platform
// (UTF-16 on Windows, bytes on POSIX), so non-ASCII paths need no conversion. Build "--opt=<path>" as
//     std::filesystem::path a("--opt="); a += some_path;
inline constexpr std::size_t kMaxCapturedOutput = 16 * 1024;

ProcessResult gretl4py_run_process (const std::vector<std::filesystem::path> &args, bool merge_stdout = false);

#endif
