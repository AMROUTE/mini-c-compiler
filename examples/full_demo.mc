int n;
int total = 0;
read(n);
while (n > 0) {
    if (n <= 2) {
        total = total + n;
    } else {
        total = total + 2;
    }
    n = n - 1;
}
write(total);
