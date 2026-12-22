#pragma once
#include <stdint.h>
#include <stddef.h>
#include <float.h>

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

typedef intptr_t VstIntPtr;
typedef int32_t VstInt32;
struct AEffect;
typedef VstIntPtr (*audioMasterCallback)(struct AEffect*,VstInt32,VstInt32,VstIntPtr,void*,float);
typedef VstIntPtr (*AEffectDispatcherProc)(struct AEffect*,VstInt32,VstInt32,VstIntPtr,void*,float);
typedef void (*AEffectProcessProc)(struct AEffect*,float**,float**,VstInt32);
typedef void (*AEffectSetParameterProc)(struct AEffect*,VstInt32,float);
typedef float (*AEffectGetParameterProc)(struct AEffect*,VstInt32);
typedef void (*AEffectProcessDoubleProc)(struct AEffect*,double**,double**,VstInt32);
typedef struct AEffect {
 VstInt32 magic;AEffectDispatcherProc dispatcher;AEffectProcessProc process;
 AEffectSetParameterProc setParameter;AEffectGetParameterProc getParameter;
 VstInt32 numPrograms,numParams,numInputs,numOutputs,flags;
 VstIntPtr resvd1,resvd2;VstInt32 initialDelay,realQualities,offQualities;
 float ioRatio;void*object,*user;VstInt32 uniqueID,version;
 AEffectProcessProc processReplacing;AEffectProcessDoubleProc processDoubleReplacing;char future[56];
} AEffect;
typedef struct VstPinProperties {char label[64];VstInt32 flags,arrangementType;char shortLabel[8];char future[48];} VstPinProperties;


/* Temporal wire layout from RE:CUE product/host_tempo.h. */
typedef struct { double sample_position,sample_rate,nanoseconds,ppq_position,tempo,bar_start,cycle_start,cycle_end; int32_t numerator,denominator,smpte_offset,smpte_rate,next_clock,flags; } VstTimeInfo;
_Static_assert(offsetof(VstTimeInfo,tempo)==32,"tempo ABI");
_Static_assert(offsetof(VstTimeInfo,flags)==84,"flags ABI");
typedef struct {int32_t type,byteSize,deltaFrames,flags,noteLength,noteOffset;unsigned char midiData[4];char detune,noteOffVelocity,reserved1,reserved2;} VstMidiEvent;
typedef struct {int32_t numEvents;intptr_t reserved;void *events[2];} VstEvents;
