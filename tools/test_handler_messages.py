"""Two video jobs must deliver separate player IDs to their own Handler callbacks."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class HandlerMessageChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_constructor_arguments_message_isolation_and_queued_lifetime(self):
        source = (Path(__file__).resolve().parents[1] / 'source/jni_fake.c').read_text()
        messages = source[source.index('/* Message.sendToTarget()'):source.index('static uint64_t g_frame_ns')]
        constructors = source[source.index('static int handler_second_arg('):source.index('static void *j_NewObject(')]
        ctor_v = source[source.index('static void *j_NewObjectV('):source.index('static void *j_NewGlobalRef(')]
        ctor_a = source[source.index('static void *j_NewObjectA '):source.index('#define j_CallStaticObjectMethodA')]
        harness = r'''
typedef unsigned int uint32_t;
typedef unsigned __int64 uintptr_t;
typedef unsigned __int64 size_t;
typedef void **va_list;
#define va_arg(ap,type) ((type)(uintptr_t)*(ap)++)
#define NULL ((void *)0)
#define TAG_QUEUED_MSG 0x514d5331
typedef int Mutex;
static void mutexLock(Mutex *m) { (void)m; }
static void mutexUnlock(Mutex *m) { (void)m; }
#define TAG_OBJECT 0x4f424a31
typedef struct { uint32_t tag; char label[64]; } FakeObject;
typedef struct { const char *cls, *name, *sig; } FakeID;
static int strcmp(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a - *b; }
static char *strcpy(char *a, const char *b) { char *r = a; while ((*a++ = *b++)) {} return r; }
static const char *strstr(const char *a, const char *b) {
    for (; *a; a++) { size_t i = 0; while (b[i] && a[i] == b[i]) i++; if (!b[i]) return a; }
    return *b ? NULL : a;
}
static uintptr_t storage[32][32];
static int used[32], live, bad, fail_alloc, fail_array, accept = 1;
static void *queued[8]; static int queued_n;
static void *fake_env;
static void *malloc(size_t n) {
    int i; if (fail_alloc) return NULL;
    if (n > sizeof storage[0]) { bad = 1; return NULL; }
    for (i = 0; i < 32; i++) if (!used[i]) { used[i] = 1; live++; return storage[i]; }
    bad = 2; return NULL;
}
static void *calloc(size_t n, size_t size) {
    size_t i; char *p = malloc(n * size); if (p) for (i = 0; i < n * size; i++) p[i] = 0; return p;
}
static void free(void *p) {
    int i; if (!p) return;
    for (i = 0; i < 32; i++) if (p == storage[i] && used[i]) { used[i] = 0; live--; return; }
    bad = 3;
}
static uint32_t nx_tag_of(void *p) { return p ? *(uint32_t *)p : 0; }
static void *reg_local(void *p) { return p; }
static int debugLogNote(const char *s, ...) { (void)s; return 0; }
static int proxy_ptr_of(void *p) { return p != NULL; }
static int runq_post(void *p, int kind) {
    if (kind != 1) bad = 4; if (accept) queued[queued_n++] = p; return accept;
}
static void *array_message;
static int arrays;
static void *j_NewObjectArray(void *e, int n, void *c, void *msg) {
    (void)e; (void)n; (void)c; if (fail_array) return NULL;
    array_message = msg; arrays++; return &array_message;
}
static void delete_local(void *p) { if (p != &array_message) bad = 5; arrays--; }
static void *intern_class(const char *c) { return (void *)c; }
static FakeID callback_method;
static void *get_id(const char *c, const char *n, const char *s) {
    callback_method.cls = c; callback_method.name = n; callback_method.sig = s; return &callback_method;
}
static void proxy_invoke(void *p, void *c, void *m, void *a);
''' + messages + r'''
static const char *class_name_of(void *p) { return p; }
static void *nx_video_java_new(const char *c, void *p) { (void)c; (void)p; return NULL; }
static void *jni_make_object(const char *c) { (void)c; return NULL; }
static void *jni_make_string(const char *c) { (void)c; return NULL; }
static char *jni_bytearray_data(void *p, int *n) { (void)p; *n = 0; return NULL; }
static void *memcpy(void *a, const void *b, size_t n) {
    size_t i; for (i = 0; i < n; i++) ((char *)a)[i] = ((const char *)b)[i]; return a;
}
''' + constructors + ctor_v + ctor_a + r'''
static void *retained;
static int delivered;
static void *expected_callback[2];
static int expected_what[2], expected_arg1[2], expected_arg2[2];
static void proxy_invoke(void *p, void *c, void *m, void *a) {
    FakeID what = {"android/os/Message", "what", "I"};
    FakeID arg1 = {"android/os/Message", "arg1", "I"};
    FakeID arg2 = {"android/os/Message", "arg2", "I"};
    (void)c; (void)m; (void)a;
    if (delivered >= 2 || p != expected_callback[delivered] ||
        *message_word(array_message, &what) != expected_what[delivered] ||
        *message_word(array_message, &arg1) != expected_arg1[delivered] ||
        *message_word(array_message, &arg2) != expected_arg2[delivered]) bad = 6;
    if (!queued_message_retain(array_message)) bad = 7;
    if (delivered) retained = array_message; else queued_message_release(array_message);
    delivered++;
}
int main(void) {
    FakeID ctor = {"android/os/Handler", "<init>", "(Landroid/os/Looper;Landroid/os/Handler$Callback;)V"};
    FakeID callback_ctor = {"android/os/Handler", "<init>", "(Landroid/os/Handler$Callback;)V"};
    FakeID obtain = {"android/os/Handler", "obtainMessage", "(III)Landroid/os/Message;"};
    FakeID word = {"android/os/Message", "arg1", "I"};
    void *args1[] = {(void *)8, (void *)1}, *args2[] = {(void *)8, (void *)2};
    void *values1[] = {0, (void *)123, (void *)(uintptr_t)-7};
    void *values2[] = {(void *)4, (void *)456, (void *)9};
    FakeHandlerMessage *h1 = j_NewObjectV(NULL, (void *)ctor.cls, &ctor, args1);
    FakeHandlerMessage *h2 = j_NewObjectA(NULL, (void *)ctor.cls, &ctor, args2);
    FakeHandlerMessage *m1, *m2;
    if (!h1 || !h2 || h1 == h2 || h1->callback != (void *)1 || h2->callback != (void *)2) return 10;
    m1 = handler_obtain_message(h1, &obtain, values1);
    m2 = handler_obtain_message(h2, &obtain, values2);
    if (!m1 || !m2 || m1 == m2 || *message_word(m1, &word) != 123 || *message_word(m2, &word) != 456) return 11;
    expected_callback[0] = (void *)1; expected_what[0] = 0; expected_arg1[0] = 123; expected_arg2[0] = -7;
    expected_callback[1] = (void *)2; expected_what[1] = 4; expected_arg1[1] = 456; expected_arg2[1] = 9;
    post_message(m1); post_message(m2);
    m1->arg1 = 999; h1->callback = (void *)99;
    free(m1); free(m2); free(h1); free(h2);
    if (queued_n != 2 || delivered || live != 2) return 12;
    handler_deliver_message(queued[0]); handler_deliver_message(queued[1]);
    if (live != 1 || !retained || ((FakeHandlerMessage *)retained)->arg1 != 456) return 21;
    queued_message_release(retained);
    if (bad || delivered != 2 || live || arrays) return 13;
    h1 = new_object_dispatch((void *)callback_ctor.cls, &callback_ctor, (void *)3, NULL);
    if (!h1 || h1->callback != (void *)3) return 14;
    m1 = handler_obtain_message(h1, &obtain, values1);
    accept = 0; post_message(m1); if (live != 2) return 15;
    accept = 1; fail_alloc = 1; post_message(m1);
    if (handler_obtain_message(h1, &obtain, values1) || live != 2) return 16;
    fail_alloc = 0; post_message(m1); fail_array = 1;
    handler_deliver_message(queued[2]); if (live != 2 || arrays || delivered != 2) return 17;
    free(m1);
    obtain.sig = "()Landroid/os/Message;";
    m1 = handler_obtain_message(h1, &obtain, NULL);
    if (!m1 || m1->what || m1->arg1 || m1->arg2) return 18;
    free(m1);
    obtain.sig = "(I)Landroid/os/Message;";
    m1 = handler_obtain_message(h1, &obtain, values2);
    if (!m1 || m1->what != 4 || m1->arg1 || m1->arg2) return 19;
    free(m1);
    obtain.sig = "(ILjava/lang/Object;)Landroid/os/Message;";
    if (handler_obtain_message(h1, &obtain, values2) || live != 1) return 20;
    free(h1);
    return bad || live ? 18 : 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-handler-messages-') as directory:
            work = Path(directory)
            (work / 'check.c').write_text(harness)
            script = work / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=work, capture_output=True)
            self.assertEqual(result.returncode, 0, (work / 'compile.log').read_text())
            self.assertEqual(subprocess.run([str(work / 'check.exe')], cwd=work).returncode, 0)
        self.assertIn('return handler_obtain_message(recv, id, va);', source)
        self.assertIn('post_message(recv); return;', source)
        self.assertIn('int *word = message_word(obj, fid);', source)
        self.assertNotIn('g_msg_what', source)
        self.assertNotIn('g_last_proxy', source)


if __name__ == '__main__':
    unittest.main()
