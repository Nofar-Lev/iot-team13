// picture_storage_on_the_board.h
// The board's own storage (FFat, nearly 10 MB, which also holds the layout and the reminders),
// in the shape that kept_pictures.h asks for. FFat.begin() has to be called before it is used.

#pragma once
#include "kept_pictures.h"

PictureStorage &pictureStorageOnTheBoard();

// For the Serial Monitor: how much of the storage is in use, in bytes
void sayHowFullTheStorageIs();
