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

#include "gretl4py_process.h"
#include <algorithm>
#include <cerrno>
#include <cstring>
#include <stdexcept>

#ifdef _WIN32
  #ifndef WIN32_LEAN_AND_MEAN
    #define WIN32_LEAN_AND_MEAN
  #endif
  #ifndef NOMINMAX
    #define NOMINMAX
  #endif
  #include <windows.h>
#else
  #include <fcntl.h>
  #include <spawn.h>
  #include <sys/types.h>
  #include <sys/wait.h>
  #include <unistd.h>
  #ifdef __APPLE__
    #include <crt_externs.h>
  #else
extern char** environ;
  #endif
#endif

#ifndef _WIN32
//////////////////////////////////////////////////
// POSIX (Linux, macOS): posix_spawn(), no shell
//////////////////////////////////////////////////
namespace {

class Fd
{
private:
    int fd_ = -1;

public:
    Fd(void) = default;
    explicit Fd(int fd) : fd_(fd)
    {
    }
    ~Fd(void)
    {
        reset();
    }
    Fd(const Fd&) = delete;
    Fd& operator=(const Fd&) = delete;

    int get(void) const
    {
        return fd_;
    }

    void reset(void)
    {
        if (fd_ >= 0)
            ::close(fd_);
        fd_ = -1;
    }
};

class SpawnFileActions
{
private:
    posix_spawn_file_actions_t fa_;

public:
    SpawnFileActions(void)
    {
        const int rc = ::posix_spawn_file_actions_init(&fa_);

        if (rc != 0)
            throw std::runtime_error(std::string("posix_spawn_file_actions_init failed: ") + std::strerror(rc));
    }
    SpawnFileActions(const SpawnFileActions&) = delete;
    ~SpawnFileActions(void)
    {
        ::posix_spawn_file_actions_destroy(&fa_);
    }
    SpawnFileActions& operator=(const SpawnFileActions&) = delete;

    posix_spawn_file_actions_t* get(void)
    {
        return &fa_;
    }
};

char** current_environ(void)
{
  #ifdef __APPLE__
    return *_NSGetEnviron(); // 'environ' cannot be referenced directly from a shared library on macOS
  #else
    return environ;
  #endif
}

} // namespace

ProcessResult gretl4py_run_process(const std::vector<std::filesystem::path>& args, bool merge_stdout)
{
    if (args.empty())
        throw std::invalid_argument("gretl4py_run_process: empty argument list");

    std::vector<char*> argv;

    for (const auto& a : args) {
        argv.push_back(const_cast<char*>(a.c_str())); // execve-style API wants non-const
    }
    argv.push_back(nullptr);

    int fds[2];

    if (::pipe(fds) != 0)
        throw std::runtime_error(std::string("pipe() failed: ") + std::strerror(errno));

    Fd read_end(fds[0]);
    Fd write_end(fds[1]);

    // the original pipe ends must not leak into the child (the copies dup2'ed onto standard descriptors does not carry this flag)
    ::fcntl(read_end.get(), F_SETFD, FD_CLOEXEC);
    ::fcntl(write_end.get(), F_SETFD, FD_CLOEXEC);

    SpawnFileActions actions;
    int rc = ::posix_spawn_file_actions_addopen(actions.get(), STDIN_FILENO, "/dev/null", O_RDONLY, 0);

    if (rc == 0) {
        if (merge_stdout)
            rc = ::posix_spawn_file_actions_adddup2(actions.get(), write_end.get(), STDOUT_FILENO);
        else
            rc = ::posix_spawn_file_actions_addopen(actions.get(), STDOUT_FILENO, "/dev/null", O_WRONLY, 0);
    }
    if (rc == 0)
        rc = ::posix_spawn_file_actions_adddup2(actions.get(), write_end.get(), STDERR_FILENO);
    if (rc != 0)
        throw std::runtime_error(std::string("cannot prepare child's file descriptors: ") + std::strerror(rc));

    pid_t pid = -1;

    rc = ::posix_spawn(&pid, argv[0], actions.get(), nullptr, argv.data(), current_environ());
    if (rc != 0)
        throw std::runtime_error("cannot start '" + args[0].string() + "': " + std::strerror(rc));

    write_end.reset(); // from now on read() returns 0 (EOF) as soon as the child has closed its captured streams

    ProcessResult res;
    char buf[4096];

    for (;;) {
        const ssize_t n = ::read(read_end.get(), buf, sizeof buf);

        if (n > 0) {
            // keep draining even when the cap is reached, otherwise a chatty child would block on a full pipe
            if (res.output_text.size() < kMaxCapturedOutput) {
                res.output_text.append(
                    buf,
                    std::min<std::size_t>(static_cast<std::size_t>(n), kMaxCapturedOutput - res.output_text.size()));
            }
        } else if (n == 0 || errno != EINTR) {
            break;
        }
    }
    read_end.reset();

    int status = 0;

    while (::waitpid(pid, &status, 0) < 0) {
        if (errno != EINTR)
            throw std::runtime_error(std::string("waitpid() failed: ") + std::strerror(errno));
    }
    if (WIFEXITED(status))
        res.exit_code = WEXITSTATUS(status);

    return res;
}

#else
//////////////////////////////////////////////////
// Windows: CreateProcessW(), no cmd.exe
//////////////////////////////////////////////////
namespace {

class Handle
{
private:
    HANDLE h_ = nullptr;

public:
    Handle(void) = default;
    explicit Handle(HANDLE h) : h_(h)
    {
    }
    ~Handle(void)
    {
        reset();
    }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;

    HANDLE get(void) const
    {
        return h_;
    }

    bool valid(void) const
    {
        return h_ != nullptr && h_ != INVALID_HANDLE_VALUE;
    }

    void reset(void)
    {
        if (valid())
            ::CloseHandle(h_);
        h_ = nullptr;
    }
};

// Quote one argument following the rules used by the MSVC runtime / CommandLineToArgvW
// ("Everyone quotes command line arguments the wrong way"): backslashes are special only
// when they precede a double quote.
std::wstring quote_argument(const std::wstring& arg)
{
    if (!arg.empty() && arg.find_first_of(L" \t\n\v\"") == std::wstring::npos)
        return arg;

    std::wstring out = L"\"";

    for (auto it = arg.begin();; ++it) {
        std::size_t backslashes = 0;

        while (it != arg.end() && *it == L'\\') {
            ++it;
            ++backslashes;
        }
        if (it == arg.end()) {
            out.append(backslashes * 2, L'\\'); // before the closing quote
            break;
        }
        if (*it == L'"') {
            out.append(backslashes * 2 + 1, L'\\');
            out.push_back(L'"');
        } else {
            out.append(backslashes, L'\\');
            out.push_back(*it);
        }
    }
    out.push_back(L'"');

    return out;
}

[[noreturn]] void throw_win_error(const std::string& what)
{
    throw std::runtime_error(what + " (Windows error " + std::to_string(::GetLastError()) + ")");
}

} // namespace

ProcessResult gretl4py_run_process(const std::vector<std::filesystem::path>& args, bool merge_stdout)
{
    if (args.empty())
        throw std::invalid_argument("gretl4py_run_process: empty argument list");

    std::wstring cmdline;

    for (std::size_t i = 0; i < args.size(); ++i) {
        if (i > 0)
            cmdline.push_back(L' ');
        cmdline += quote_argument(args[i].wstring());
    }

    SECURITY_ATTRIBUTES sa = {};

    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;

    HANDLE r = nullptr, w = nullptr;

    if (!::CreatePipe(&r, &w, &sa, 0))
        throw_win_error("CreatePipe failed");

    Handle read_end(r);
    Handle write_end(w);

    if (!::SetHandleInformation(read_end.get(), HANDLE_FLAG_INHERIT, 0))
        throw_win_error("SetHandleInformation failed");

    Handle nul(::CreateFileW(L"NUL",
                             GENERIC_READ | GENERIC_WRITE,
                             FILE_SHARE_READ | FILE_SHARE_WRITE,
                             &sa,
                             OPEN_EXISTING,
                             FILE_ATTRIBUTE_NORMAL,
                             nullptr));

    if (!nul.valid())
        throw_win_error("cannot open NUL");

    STARTUPINFOW si = {};

    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = nul.get();
    si.hStdOutput = merge_stdout ? write_end.get() : nul.get();
    si.hStdError = write_end.get();

    PROCESS_INFORMATION pi = {};

    // note: with bInheritHandles = TRUE the child inherits every inheritable handle of this process;
    // PROC_THREAD_ATTRIBUTE_HANDLE_LIST would restrict that to the three handles above if it ever matters
    if (!::CreateProcessW(
            args[0].c_str(), cmdline.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi))
        throw_win_error("cannot start '" + args[0].string() + "'");

    Handle process(pi.hProcess);
    Handle thread(pi.hThread);

    write_end.reset(); // so that ReadFile() fails with ERROR_BROKEN_PIPE when the child is gone

    ProcessResult res;
    char buf[4096];
    DWORD n = 0;

    while (::ReadFile(read_end.get(), buf, sizeof buf, &n, nullptr) && n > 0) {
        if (res.output_text.size() < kMaxCapturedOutput)
            res.output_text.append(buf, std::min<std::size_t>(n, kMaxCapturedOutput - res.output_text.size()));
    }

    ::WaitForSingleObject(process.get(), INFINITE);

    DWORD code = 0;

    if (!::GetExitCodeProcess(process.get(), &code))
        throw_win_error("GetExitCodeProcess failed");
    res.exit_code = static_cast<int>(code);

    return res;
}

#endif
