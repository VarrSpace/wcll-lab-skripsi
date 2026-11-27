/* Generator UDP laju tetap untuk demo: `udpgen send IP PORT BPS` atau `udpgen sink PORT`.
 * Dipakai karena iperf3 3.17 di image Alpine memakan CPU besar pada laptop 2 core.
 * Eksperimen skripsi tetap memakai iperf3. Muatan 1448 byte, sama seperti iperf3 3.9 di VM. */
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>

#define PAYLOAD 1448

int main(int argc, char **argv) {
    static char buf[2048];
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    if (argc == 3 && !strcmp(argv[1], "sink")) {
        addr.sin_port = htons(atoi(argv[2]));
        addr.sin_addr.s_addr = htonl(INADDR_ANY);
        if (bind(fd, (struct sockaddr *)&addr, sizeof addr)) { perror("bind"); return 1; }
        for (;;) recv(fd, buf, sizeof buf, 0);
    }
    if (argc != 5 || strcmp(argv[1], "send")) {
        fprintf(stderr, "pakai: udpgen send IP PORT BPS | udpgen sink PORT\n");
        return 2;
    }
    addr.sin_port = htons(atoi(argv[3]));
    inet_aton(argv[2], &addr.sin_addr);
    long long gap_ns = (long long)(PAYLOAD * 8 * 1e9 / atof(argv[4]));
    struct timespec next;
    clock_gettime(CLOCK_MONOTONIC, &next);
    for (;;) {
        sendto(fd, buf, PAYLOAD, 0, (struct sockaddr *)&addr, sizeof addr);
        next.tv_nsec += gap_ns;
        while (next.tv_nsec >= 1000000000L) { next.tv_nsec -= 1000000000L; next.tv_sec++; }
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
    }
}
