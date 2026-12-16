#pragma once
// Sockets on Linux and Windows behind one small set of calls (private to this library). A socket is an int on both:
// Windows' SOCKET values are small handles and fit.
#include <cstddef>
#include <string>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <arpa/inet.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#endif

namespace fdm::world_host::net {

#ifdef _WIN32
using PollFd = WSAPOLLFD;
#else
using PollFd = pollfd;
#endif

void start();                                    // once per process, before any socket (Windows needs it)
int tcp_socket();                                // a non-blocking TCP socket; -1 on failure
int accept_from(int listen_fd, sockaddr_in* a);  // the next waiting connection, non-blocking; -1 when none
void close_socket(int fd);
void set_option(int fd, int level, int name, int value);
void listen_alone(int fd);                       // the port is ours alone, yet free again right after we close
int socket_error(int fd);                        // SO_ERROR
PollFd poll_of(int fd, short events);
int poll_all(PollFd* fds, std::size_t n, int timeout_ms);
long long recv_some(int fd, char* buf, std::size_t n);
long long send_some(int fd, const char* data, std::size_t n);
bool would_block();                              // the last call had nothing to do now (try again later)
bool in_progress();                              // the last connect is on its way
std::string last_error();
std::string error_text(int code);

// A descriptor another thread can make readable, to end a poll early.
int wake_open();
void wake_signal(int fd);
void wake_drain(int fd);
void wake_close(int fd);

}  // namespace fdm::world_host::net
