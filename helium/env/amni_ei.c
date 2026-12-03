#include <libei-1.0/libei.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static void msleep(int ms) {
	struct timespec ts = { ms / 1000, (long)(ms % 1000) * 1000000L };
	nanosleep(&ts, NULL);
}

static void pump(struct ei *ei, int timeout_ms, struct ei_device **kbd, struct ei_device **ptr, struct ei_device **abs_ptr, struct ei_device **btn) {
	struct pollfd pfd = { .fd = ei_get_fd(ei), .events = POLLIN };
	if (poll(&pfd, 1, timeout_ms) > 0) ei_dispatch(ei);
	struct ei_event *ev;
	while ((ev = ei_get_event(ei)) != NULL) {
		enum ei_event_type t = ei_event_get_type(ev);
		if (t == EI_EVENT_SEAT_ADDED) {
			struct ei_seat *s = ei_event_get_seat(ev);
			ei_seat_bind_capabilities(s, EI_DEVICE_CAP_KEYBOARD, EI_DEVICE_CAP_POINTER,
				EI_DEVICE_CAP_POINTER_ABSOLUTE, EI_DEVICE_CAP_BUTTON, EI_DEVICE_CAP_SCROLL, NULL);
		} else if (t == EI_EVENT_DEVICE_RESUMED) {
			struct ei_device *d = ei_event_get_device(ev);
			if (ei_device_has_capability(d, EI_DEVICE_CAP_KEYBOARD) && !*kbd) *kbd = ei_device_ref(d);
			if (ei_device_has_capability(d, EI_DEVICE_CAP_POINTER) && !*ptr) *ptr = ei_device_ref(d);
			if (ei_device_has_capability(d, EI_DEVICE_CAP_POINTER_ABSOLUTE) && !*abs_ptr) *abs_ptr = ei_device_ref(d);
			if (ei_device_has_capability(d, EI_DEVICE_CAP_BUTTON) && !*btn) *btn = ei_device_ref(d);
		}
		ei_event_unref(ev);
	}
}

int main(int argc, char **argv) {
	if (argc < 2) return 1;
	struct ei *ei = ei_new_sender(NULL);
	if (!ei || ei_setup_backend_socket(ei, NULL) < 0) {
		fprintf(stderr, "amni-ei: failed to connect to LIBEI_SOCKET\n");
		return 1;
	}
	struct ei_device *kbd = NULL, *ptr = NULL, *abs_ptr = NULL, *btn = NULL;
	for (int i = 0; i < 40 && (!kbd || !ptr || !btn); i++) {
		pump(ei, 20, &kbd, &ptr, &abs_ptr, &btn);
	}

	static uint32_t seq = 1;
	const char *cmd = argv[1];
	if (strcmp(cmd, "key") == 0 && argc >= 3 && kbd) {
		uint32_t kc = (uint32_t)atoi(argv[2]);
		int ms = argc >= 4 ? atoi(argv[3]) : 80;
		if (ms < 50) ms = 50;
		ei_device_start_emulating(kbd, seq++);
		ei_device_keyboard_key(kbd, kc, true);
		ei_device_frame(kbd, ei_now(ei));
		ei_dispatch(ei);
		msleep(ms);
		ei_device_keyboard_key(kbd, kc, false);
		ei_device_frame(kbd, ei_now(ei));
		ei_dispatch(ei);
	} else if (strcmp(cmd, "click") == 0 && argc >= 4) {
		double x = atof(argv[2]), y = atof(argv[3]);
		uint32_t b = argc >= 5 ? (uint32_t)strtoul(argv[4], NULL, 0) : 0x110;
		if (abs_ptr) {
			ei_device_start_emulating(abs_ptr, seq++);
			ei_device_pointer_motion_absolute(abs_ptr, x, y);
			if (ei_device_has_capability(abs_ptr, EI_DEVICE_CAP_BUTTON)) {
				ei_device_button_button(abs_ptr, b, true);
				ei_device_frame(abs_ptr, ei_now(ei));
				ei_dispatch(ei);
				msleep(60);
				ei_device_button_button(abs_ptr, b, false);
			}
			ei_device_frame(abs_ptr, ei_now(ei));
			ei_dispatch(ei);
		} else if (btn) {
			ei_device_start_emulating(btn, seq++);
			ei_device_button_button(btn, b, true);
			ei_device_frame(btn, ei_now(ei));
			ei_dispatch(ei);
			msleep(60);
			ei_device_button_button(btn, b, false);
			ei_device_frame(btn, ei_now(ei));
			ei_dispatch(ei);
		}
	} else if (strcmp(cmd, "rel") == 0 && argc >= 4 && ptr) {
		double dx = atof(argv[2]), dy = atof(argv[3]);
		int steps = 8;
		ei_device_start_emulating(ptr, seq++);
		for (int s = 0; s < steps; s++) {
			ei_device_pointer_motion(ptr, dx / steps, dy / steps);
			ei_device_frame(ptr, ei_now(ei));
			ei_dispatch(ei);
			msleep(12);
		}
	} else {
		fprintf(stderr, "amni-ei: missing device or bad args for %s (kbd=%p ptr=%p abs=%p btn=%p)\n",
			cmd, (void*)kbd, (void*)ptr, (void*)abs_ptr, (void*)btn);
		return 1;
	}
	msleep(80);
	pump(ei, 20, &kbd, &ptr, &abs_ptr, &btn);
	if (kbd) ei_device_unref(kbd);
	if (ptr) ei_device_unref(ptr);
	if (abs_ptr) ei_device_unref(abs_ptr);
	if (btn) ei_device_unref(btn);
	ei_unref(ei);
	return 0;
}
